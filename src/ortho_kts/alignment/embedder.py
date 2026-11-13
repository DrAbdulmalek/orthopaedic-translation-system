"""Optional semantic embedder (sentence-transformers / LaBSE / BGE-M3).

Never required: the system degrades gracefully to the lexical similarity
when the package or the model weights are unavailable (offline machines,
first run, CI).  Models are loaded from a local cache only — no data ever
leaves the machine.
"""

from __future__ import annotations

from typing import Callable, Optional


class SemanticEmbedder:
    """Wraps a multilingual sentence-transformers model."""

    def __init__(self, model_name: str = "sentence-transformers/LaBSE") -> None:
        from sentence_transformers import SentenceTransformer  # noqa: deferred import

        self.model_name = model_name
        self.model = SentenceTransformer(model_name)

    def similarity(self, a: str, b: str) -> float:
        import numpy as np

        va, vb = self.model.encode([a, b], normalize_embeddings=True)
        return float(np.dot(va, vb))

    def pairwise(self, src: list[str], tgt: list[str]) -> list[list[float]]:
        """Full similarity matrix (len(src) × len(tgt))."""
        import numpy as np

        es = self.model.encode(src, normalize_embeddings=True)
        et = self.model.encode(tgt, normalize_embeddings=True)
        return (np.asarray(es) @ np.asarray(et).T).tolist()


def build_embedder(model_name: Optional[str] = None) -> Optional[SemanticEmbedder]:
    """Return an embedder if possible, else ``None`` (lexical-only mode)."""
    try:
        return SemanticEmbedder(model_name) if model_name else SemanticEmbedder()
    except Exception:  # ImportError, model download failure, no network, ...
        return None


def make_similarity_fn(
    embedder: Optional[SemanticEmbedder] = None,
    lexical_fn: Callable[[str, str], float] = None,
) -> Callable[[str, str], float]:
    """Blend lexical + semantic similarity into one function in [0, 1].

    With an embedder: 0.45 lexical + 0.45 semantic + 0.10 number match.
    Without: pure lexical composite.
    """
    from .similarity import lexical_similarity, number_match

    lexical_fn = lexical_fn or lexical_similarity

    if embedder is None:
        return lexical_fn

    def _sim(a: str, b: str) -> float:
        lex = lexical_fn(a, b)
        sem = embedder.similarity(a, b)
        return 0.45 * lex + 0.45 * max(0.0, min(1.0, sem)) + 0.10 * number_match(a, b)

    return _sim
