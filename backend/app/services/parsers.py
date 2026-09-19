"""Mime-based file → plain-text parsers used by the ingestion pipeline."""

from __future__ import annotations

from io import BytesIO


class ParserError(Exception):
    pass


def _decode_text(data: bytes) -> str:
    for enc in ("utf-8", "utf-16", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def parse_txt(data: bytes) -> str:
    return _decode_text(data)


def parse_pdf(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise ParserError("pypdf not installed") from e
    try:
        reader = PdfReader(BytesIO(data))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as e:  # noqa: BLE001
        raise ParserError(f"pdf parse failed: {e}") from e


def parse_docx(data: bytes) -> str:
    try:
        from docx import Document
    except ImportError as e:
        raise ParserError("python-docx not installed") from e
    try:
        doc = Document(BytesIO(data))
        blocks: list[str] = []
        for p in doc.paragraphs:
            t = (p.text or "").strip()
            if t:
                blocks.append(t)
        return "\n\n".join(blocks)
    except Exception as e:  # noqa: BLE001
        raise ParserError(f"docx parse failed: {e}") from e


MIME_TO_PARSER = {
    "text/plain": parse_txt,
    "text/markdown": parse_txt,
    "application/pdf": parse_pdf,
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": parse_docx,
    # DOCX often uploaded as this too:
    "application/msword": parse_docx,
}

ALLOWED_MIME = frozenset(MIME_TO_PARSER)


def parse(mime_type: str, data: bytes) -> str:
    fn = MIME_TO_PARSER.get(mime_type)
    if fn is None:
        raise ParserError(f"unsupported mime type: {mime_type}")
    return fn(data)
