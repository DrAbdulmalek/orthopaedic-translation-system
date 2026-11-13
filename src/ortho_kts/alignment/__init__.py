"""Alignment package: similarity measures, optional embeddings, DP aligner."""

from .aligner import Alignment, AlignmentResult, align, flag_issues
from .embedder import build_embedder, make_similarity_fn
from .similarity import lexical_similarity

__all__ = [
    "Alignment",
    "AlignmentResult",
    "align",
    "flag_issues",
    "build_embedder",
    "make_similarity_fn",
    "lexical_similarity",
]
