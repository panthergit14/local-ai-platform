from local_ai.infrastructure.documents import chunk_text


def test_chunk_text_keeps_small_paragraphs() -> None:
    text = "Alpha paragraph.\n\nBeta paragraph."
    chunks = chunk_text(text, chunk_chars=100, overlap_chars=10)
    assert chunks == [text]


def test_chunk_text_splits_large_text() -> None:
    chunks = chunk_text("a" * 250, chunk_chars=100, overlap_chars=20)
    assert len(chunks) >= 3
    assert all(len(chunk) <= 100 for chunk in chunks)
