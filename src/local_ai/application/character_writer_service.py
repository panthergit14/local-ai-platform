from __future__ import annotations

from local_ai.domain.ports import WriterPort


class CharacterWriterService:
    """Generate text with optional generic character-profile context."""

    def __init__(self, writer: WriterPort) -> None:
        self.writer = writer

    def generate(self, prompt: str, character: dict | None = None) -> str:
        profile_context = ""
        if character:
            profile_context = (
                "\n\nCHARACTER PROFILE\n"
                f"Name: {character.get('name', '')}\n"
                f"Setting: {character.get('description', '')}\n"
                f"Generation notes: {character.get('generation_prompt', '')}\n"
                f"Other notes: {character.get('notes', '')}\n"
            )

        system = (
            "You are a local creative-writing assistant. "
            "Preserve user-defined canon and do not silently invent fixed project facts "
            "when supplied context does not support them."
            + profile_context
        )
        return self.writer.generate(prompt, system=system)
