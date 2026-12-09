from pathlib import Path

from local_ai.infrastructure.character_store import CharacterProfileStore


def test_character_profile_can_be_created_and_updated(tmp_path: Path) -> None:
    store = CharacterProfileStore(tmp_path / "characters")
    created = store.upsert(
        name="Test Hero",
        description="A hero.",
        generation_prompt="blue hair",
    )
    assert created["character_id"] == "test_hero"

    updated = store.upsert(
        character_id=created["character_id"],
        name="Test Hero",
        description="Updated.",
    )
    assert updated["description"] == "Updated."
    assert len(store.list()) == 1
