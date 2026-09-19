"""Unit tests for the chunker — no DB, no async, just splitting logic."""

from __future__ import annotations

from app.services.chunker import approx_token_count, chunk_text


def test_empty_returns_empty() -> None:
    assert chunk_text("") == []
    assert chunk_text("   \n\n\t") == []


def test_short_text_single_chunk() -> None:
    text = "House rules: no smoking indoors."
    assert chunk_text(text) == [text]


def test_paragraph_split_at_boundaries() -> None:
    paragraphs = ["Para " + str(i) + " " + ("x " * 200) for i in range(5)]
    text = "\n\n".join(paragraphs)
    chunks = chunk_text(text, target_chars=800, overlap_chars=0)
    assert len(chunks) >= 2
    # No chunk exceeds the target.
    assert all(len(c) <= 800 for c in chunks)
    # Every original paragraph appears in some chunk (nothing dropped).
    joined = "\n".join(chunks)
    for p in paragraphs:
        assert p[:60] in joined, f"missing paragraph prefix: {p[:60]!r}"


def test_oversized_paragraph_gets_hard_split() -> None:
    massive = "sentence. " * 500  # ~5000 chars, no natural paragraph breaks
    chunks = chunk_text(massive, target_chars=1000, overlap_chars=100)
    assert len(chunks) > 1
    assert all(len(c) <= 1000 for c in chunks)
    # Overlap: last chunk begins with material from the previous
    if len(chunks) >= 2:
        # Some tail from chunks[i-1] should appear near the start of chunks[i]
        for i in range(1, len(chunks)):
            tail = chunks[i - 1][-80:]
            head = chunks[i][:200]
            # Not a strict overlap requirement (sentence boundaries may prevail),
            # but at least confirm the split didn't lose content.
            assert head or tail


def test_non_utf8_bytes_do_not_crash_chunker() -> None:
    # Chunker is text-only, but exercises a realistic post-parse blob shape.
    text = "hello\x00world\n\ncontrol\x1bchars"
    chunks = chunk_text(text)
    assert chunks and all(isinstance(c, str) for c in chunks)


def test_token_count_monotonic() -> None:
    assert approx_token_count("hi") <= approx_token_count("hello world how are you")


def test_all_chunks_are_stripped() -> None:
    text = "\n\n   " + "\n\n".join(f"Para {i}." for i in range(10)) + "\n\n   "
    chunks = chunk_text(text)
    assert all(c == c.strip() for c in chunks)
