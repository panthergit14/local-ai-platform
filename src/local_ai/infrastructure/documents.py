from __future__ import annotations

from pathlib import Path

SUPPORTED_TEXT_SUFFIXES = {".md", ".txt"}


def iter_text_files(path: Path):
    """Yield supported local text files in deterministic order."""
    if path.is_file():
        if path.suffix.lower() in SUPPORTED_TEXT_SUFFIXES:
            yield path
        return

    for candidate in sorted(path.rglob("*")):
        if candidate.is_file() and candidate.suffix.lower() in SUPPORTED_TEXT_SUFFIXES:
            yield candidate


def read_text(path: Path) -> str:
    """Read a text knowledge file with tolerant UTF-8 decoding."""
    return path.read_text(encoding="utf-8", errors="replace")


def chunk_text(
    text: str,
    chunk_chars: int = 1800,
    overlap_chars: int = 200,
) -> list[str]:
    """Split text into mostly paragraph-aligned chunks.

    Oversized paragraphs are split by character windows. Overlap is applied
    between adjacent chunks to reduce context loss at boundaries.
    """
    if chunk_chars <= 0:
        raise ValueError("chunk_chars must be positive.")
    if overlap_chars < 0 or overlap_chars >= chunk_chars:
        raise ValueError("overlap_chars must be >= 0 and < chunk_chars.")

    paragraphs = [part.strip() for part in text.split("\n\n") if part.strip()]
    chunks: list[str] = []
    current = ""

    def flush() -> None:
        nonlocal current
        if current.strip():
            chunks.append(current.strip())
            current = ""

    for paragraph in paragraphs:
        if len(paragraph) > chunk_chars:
            flush()
            step = chunk_chars - overlap_chars
            start = 0
            while start < len(paragraph):
                piece = paragraph[start : start + chunk_chars].strip()
                if piece:
                    chunks.append(piece)
                if start + chunk_chars >= len(paragraph):
                    break
                start += step
            continue

        candidate = paragraph if not current else f"{current}\n\n{paragraph}"
        if len(candidate) <= chunk_chars:
            current = candidate
            continue

        previous = current
        flush()
        if overlap_chars and previous:
            tail = previous[-overlap_chars:].strip()
            current = f"{tail}\n\n{paragraph}" if tail else paragraph
        else:
            current = paragraph

        if len(current) > chunk_chars:
            flush()
            chunks.extend(
                chunk_text(
                    paragraph,
                    chunk_chars=chunk_chars,
                    overlap_chars=overlap_chars,
                )
            )

    flush()
    return chunks
