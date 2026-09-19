"""Text chunker.

Splits a document into chunks close to a target size, preferring paragraph
boundaries → sentence boundaries → hard character split as a last resort.
Uses character counts (with tokens ≈ chars / 4) instead of a real tokeniser
so it works identically for the fake and real embedders.
"""

from __future__ import annotations

import re

# Approximates OpenAI's guidance for embedding-3-small: ≤ 8k tokens per input,
# ~500 tokens per chunk is a common sweet spot for retrieval.
DEFAULT_TARGET_CHARS = 2000
DEFAULT_OVERLAP_CHARS = 200

_PARA_SEP = re.compile(r"\n\s*\n+")
_SENT_SEP = re.compile(r"(?<=[.!?])\s+")


def approx_token_count(text: str) -> int:
    """Rough OpenAI-esque token count. Real tokenisers do BPE; we do chars/4."""
    return max(1, (len(text) + 3) // 4)


def _hard_split(text: str, target: int, overlap: int) -> list[str]:
    """Overlapping character-level windows — used when no separator gets us small enough."""
    if target <= 0:
        return [text]
    step = max(1, target - overlap)
    out: list[str] = []
    i = 0
    while i < len(text):
        out.append(text[i : i + target])
        if i + target >= len(text):
            break
        i += step
    return out


def _split_paragraph(paragraph: str, target: int, overlap: int) -> list[str]:
    """Break an oversized paragraph on sentence boundaries; fall back to hard split."""
    if len(paragraph) <= target:
        return [paragraph]
    sentences = _SENT_SEP.split(paragraph)
    chunks: list[str] = []
    current = ""
    for sent in sentences:
        candidate = f"{current} {sent}".strip() if current else sent
        if len(candidate) <= target:
            current = candidate
        else:
            if current:
                chunks.append(current)
                current = ""
            if len(sent) > target:
                chunks.extend(_hard_split(sent, target, overlap))
            else:
                current = sent
    if current:
        chunks.append(current)
    return chunks


def chunk_text(
    text: str,
    *,
    target_chars: int = DEFAULT_TARGET_CHARS,
    overlap_chars: int = DEFAULT_OVERLAP_CHARS,
) -> list[str]:
    """Return a list of chunks, each ≤ ``target_chars`` characters.

    Preserves paragraph boundaries whenever possible. Two neighbouring chunks
    do NOT overlap when we split on paragraphs — the paragraph itself is the
    semantic unit, and re-embedding half-paragraphs adds noise. Overlap only
    kicks in when we're forced to hard-split a single oversized block.
    """
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= target_chars:
        return [text]

    paragraphs = [p.strip() for p in _PARA_SEP.split(text) if p.strip()]
    if not paragraphs:
        return _hard_split(text, target_chars, overlap_chars)

    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        # If the paragraph itself is too big, flush the buffer and split it.
        if len(para) > target_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_split_paragraph(para, target_chars, overlap_chars))
            continue

        candidate = f"{current}\n\n{para}" if current else para
        if len(candidate) <= target_chars:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = para

    if current:
        chunks.append(current)
    return chunks
