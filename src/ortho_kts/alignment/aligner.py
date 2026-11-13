"""Sentence-level alignment via dynamic programming over merge operations.

Supports the four alignment types required by the project:

* ``1:1``  — one source sentence ↔ one target sentence
* ``1:N``  — one source sentence ↔ several target sentences (translator split)
* ``N:1``  — several source sentences ↔ one target sentence (translator merge)
* ``UNALIGNED`` — sentence with no clear counterpart (suspected omission or
  addition), surfaced for human review instead of polluting the TM.

The DP maximizes the total similarity score over the whole chapter; a merge
of k pairs is mildly discounted (0.95^(k-1)) to prefer simple operations, and
splits below the ``floor`` are forbidden — forcing the aligner to emit a
skip (UNALIGNED) instead of a garbage match.  Skips carry a cost so omissions
are only emitted when better alternatives do not exist.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

MAX_JOIN = 3
_NEG = float("-inf")


@dataclass
class Alignment:
    """One alignment decision between source and target sentence runs."""

    src_indexes: list[int]          # 0-based indexes into the source list
    tgt_indexes: list[int]          # 0-based indexes into the target list
    align_type: str                 # "1:1" | "1:2" | "2:1" | "3:1" | "UNALIGNED_SRC" | "UNALIGNED_TGT"
    confidence: float               # composite score in [0, 1]
    breakdown: dict = field(default_factory=dict)

    @property
    def is_unaligned(self) -> bool:
        return self.align_type.startswith("UNALIGNED")


@dataclass
class AlignmentResult:
    alignments: list[Alignment]
    dp_score: float
    skipped_src: int
    skipped_tgt: int

    @property
    def type_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for a in self.alignments:
            counts[a.align_type] = counts.get(a.align_type, 0) + 1
        return counts


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def align(
    src: list[str],
    tgt: list[str],
    sim_fn: Callable[[str, str], float],
    max_join: int = MAX_JOIN,
    floor: float = 0.18,
    skip_cost: float = 0.35,
    merge_discount: float = 0.95,
) -> AlignmentResult:
    """Align two sentence lists; returns :class:`AlignmentResult`.

    ``floor``   — minimum mean similarity for a merge to be considered.
    ``skip_cost`` — penalty per UNALIGNED sentence (both directions).
    """
    n, m = len(src), len(tgt)
    dp = [[_NEG] * (m + 1) for _ in range(n + 1)]
    back: list[list[Optional[tuple[int, int, tuple[int, int], str]]]] = [
        [None] * (m + 1) for _ in range(n + 1)
    ]
    dp[0][0] = 0.0

    for i in range(n + 1):
        for j in range(m + 1):
            if dp[i][j] == _NEG:
                continue
            base = dp[i][j]
            # pure skips (both directions, one sentence at a time)
            for di, dj, kind in ((1, 0, "UNALIGNED_SRC"), (0, 1, "UNALIGNED_TGT")):
                if i + di <= n and j + dj <= m:
                    cand = base - skip_cost
                    if cand > dp[i + di][j + dj]:
                        dp[i + di][j + dj] = cand
                        back[i + di][j + dj] = (i, j, (di, dj), kind)
            # merges 1:1, 1:2, 1:3, 2:1, 3:1 … up to max_join
            for di in range(1, max_join + 1):
                if i + di > n:
                    break
                for dj in range(1, max_join + 1):
                    if j + dj > m:
                        break
                    k = di * dj
                    if k > max_join:  # keep ops bounded: 1:1, 1:2, 1:3, 2:1, 3:1, 2:2 discouraged
                        continue
                    vals = [sim_fn(src[i + a], tgt[j + b]) for a in range(di) for b in range(dj)]
                    mean = _mean(vals)
                    if mean < floor:
                        continue
                    score = mean * (merge_discount ** (k - 1))
                    cand = base + score
                    if cand > dp[i + di][j + dj]:
                        dp[i + di][j + dj] = cand
                        back[i + di][j + dj] = (i, j, (di, dj), f"{di}:{dj}")

    if dp[n][m] == _NEG:  # degenerate — everything unaligned
        result = [
            Alignment([i], [], "UNALIGNED_SRC", 0.0) for i in range(n)
        ] + [
            Alignment([], [j], "UNALIGNED_TGT", 0.0) for j in range(m)
        ]
        return AlignmentResult(result, 0.0, n, m)

    # backtrace
    alignments: list[Alignment] = []
    i, j = n, m
    while i > 0 or j > 0:
        prev = back[i][j]
        if prev is None:  # should not happen; safety net
            if i > 0:
                alignments.append(Alignment([i - 1], [], "UNALIGNED_SRC", 0.0))
                i -= 1
                continue
            alignments.append(Alignment([], [j - 1], "UNALIGNED_TGT", 0.0))
            j -= 1
            continue
        pi, pj, (di, dj), kind = prev
        if kind.startswith("UNALIGNED"):
            conf = 0.0
            alignments.append(
                Alignment([pi] if di else [], [pj] if dj else [], kind, conf)
            )
        else:
            vals = [sim_fn(src[pi + a], tgt[pj + b]) for a in range(di) for b in range(dj)]
            mean = _mean(vals)
            alignments.append(
                Alignment(
                    list(range(pi, pi + di)),
                    list(range(pj, pj + dj)),
                    kind,
                    round(mean, 4),
                    {"mean_similarity": round(mean, 4), "pairs": di * dj},
                )
            )
        i, j = pi, pj

    alignments.reverse()
    skipped_src = sum(1 for a in alignments if a.align_type == "UNALIGNED_SRC")
    skipped_tgt = sum(1 for a in alignments if a.align_type == "UNALIGNED_TGT")
    return AlignmentResult(alignments, dp[n][m], skipped_src, skipped_tgt)


def flag_issues(result: AlignmentResult, low_confidence: float = 0.45) -> list[dict]:
    """Produce QA flags for a finished alignment run.

    Flags: LOW_CONFIDENCE for confident-but-weak merges, SUSPECTED_OMISSION
    for skipped source sentences (translator may have dropped them), and
    SUSPECTED_ADDITION for target-only sentences.
    """
    flags: list[dict] = []
    for idx, a in enumerate(result.alignments, start=1):
        if not a.is_unaligned and a.confidence < low_confidence:
            flags.append({"flag_type": "LOW_CONFIDENCE", "alignment_index": idx, "detail": f"confidence {a.confidence:.2f} < {low_confidence}"})
        if a.align_type == "UNALIGNED_SRC":
            flags.append({"flag_type": "SUSPECTED_OMISSION", "alignment_index": idx, "detail": "source sentence has no target counterpart"})
        if a.align_type == "UNALIGNED_TGT":
            flags.append({"flag_type": "SUSPECTED_ADDITION", "alignment_index": idx, "detail": "target sentence has no source counterpart"})
    return flags
