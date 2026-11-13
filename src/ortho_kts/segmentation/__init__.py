"""Segmentation package: SRX-inspired sentence splitting + Arabic normalization."""

from .segment import segment_text, split_paragraphs, split_sentences

__all__ = ["segment_text", "split_paragraphs", "split_sentences"]
