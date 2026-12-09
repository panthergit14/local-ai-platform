from __future__ import annotations

from pathlib import Path

from local_ai.domain.models import StoredChunk
from local_ai.domain.ports import EmbeddingPort, VectorStorePort, WriterPort
from local_ai.infrastructure.documents import chunk_text, iter_text_files, read_text


class RagService:
    """Index local project knowledge and answer with retrieved context."""

    def __init__(
        self,
        embedder: EmbeddingPort,
        store: VectorStorePort,
        writer: WriterPort,
        chunk_chars: int = 1800,
        overlap_chars: int = 200,
    ) -> None:
        self.embedder = embedder
        self.store = store
        self.writer = writer
        self.chunk_chars = chunk_chars
        self.overlap_chars = overlap_chars

    def index(self, path: Path) -> tuple[int, int]:
        files = 0
        chunks_written = 0

        for document in iter_text_files(path):
            text = read_text(document)
            chunks = chunk_text(
                text,
                chunk_chars=self.chunk_chars,
                overlap_chars=self.overlap_chars,
            )
            if not chunks:
                self.store.replace_source(str(document), [])
                files += 1
                continue

            embeddings = self.embedder.embed(chunks)
            if len(embeddings) != len(chunks):
                raise RuntimeError(
                    f"Embedding count mismatch for {document}: "
                    f"{len(chunks)} chunks, {len(embeddings)} embeddings."
                )

            stored = [
                StoredChunk(
                    source=str(document),
                    chunk_index=index,
                    content=content,
                    embedding=embedding,
                )
                for index, (content, embedding) in enumerate(zip(chunks, embeddings))
            ]
            self.store.replace_source(str(document), stored)
            files += 1
            chunks_written += len(stored)

        return files, chunks_written

    def ask(self, question: str, top_k: int = 5) -> tuple[str, list[StoredChunk]]:
        query_embedding = self.embedder.embed([question])[0]
        hits = self.store.search(query_embedding, top_k)

        context_parts = [
            f"[Source: {hit.source}#chunk-{hit.chunk_index}]\n{hit.content}"
            for hit in hits
        ]
        context = "\n\n---\n\n".join(context_parts)

        system = (
            "You answer using the supplied local project context. "
            "Treat that context as the project's current source of truth. "
            "If the context does not support a requested factual project detail, "
            "say that it is not present instead of inventing it. "
            "When useful, mention the source file path."
        )
        prompt = (
            f"LOCAL PROJECT CONTEXT:\n{context or '(no relevant context found)'}"
            f"\n\nQUESTION:\n{question}"
        )
        answer = self.writer.generate(prompt, system=system)
        return answer, hits
