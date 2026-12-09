from pathlib import Path

from local_ai.application.character_identity_service import CharacterIdentityService


class FakeEmbedder:
    def image_embedding(self, image_path: Path) -> list[float]:
        if image_path.name.startswith("ref"):
            return [1.0, 0.0]
        if image_path.name == "same.png":
            return [1.0, 0.0]
        return [0.0, 1.0]


def test_identity_score_prefers_reference_like_image(tmp_path: Path) -> None:
    ref = tmp_path / "ref.png"
    same = tmp_path / "same.png"
    other = tmp_path / "other.png"
    ref.touch()
    same.touch()
    other.touch()

    service = CharacterIdentityService(FakeEmbedder(), [ref])

    assert service.score(same) > service.score(other)
