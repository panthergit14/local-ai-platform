from __future__ import annotations

from local_ai.domain.ports import WriterPort


class WriterService:
    """Application-level text generation service."""

    def __init__(self, writer: WriterPort) -> None:
        self.writer = writer

    def generate(self, prompt: str) -> str:
        system = (
            "You are a local creative-writing assistant. "
            "Preserve user-defined canon and distinguish sourced facts from invention "
            "when the distinction matters. Reply in the user's language."
        )
        return self.writer.generate(prompt, system=system)
