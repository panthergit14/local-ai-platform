from pathlib import Path

from PIL import Image

from local_ai.application.preparation_service import ReviewService, SidecarService


class FakeTagger:
    def tag(self, image_path: Path) -> list[str]:
        return ["1girl", "blue hair"]


class FakeCaptioner:
    def caption(self, image_path: Path) -> str:
        return "A blue-haired character."


def _image(path: Path) -> None:
    Image.new("RGB", (16, 16), "white").save(path)


def test_sidecars_can_be_combined(tmp_path: Path) -> None:
    image = tmp_path / "sample.png"
    _image(image)
    service = SidecarService(FakeTagger(), FakeCaptioner())
    assert service.tag_folder(tmp_path) == 1
    assert service.caption_folder(tmp_path, append=True) == 1
    text = image.with_suffix(".txt").read_text(encoding="utf-8")
    assert "1girl, blue hair" in text
    assert "A blue-haired character." in text


def test_review_moves_image_and_sidecar(tmp_path: Path) -> None:
    raw = tmp_path / "raw" / "sample"
    raw.mkdir(parents=True)
    image = raw / "a.png"
    _image(image)
    image.with_suffix(".txt").write_text("tag", encoding="utf-8")

    review_root = tmp_path / "review"
    moved, destination = ReviewService(review_root).promote(raw)

    assert moved == 1
    assert (destination / "a.png").exists()
    assert (destination / "a.txt").exists()
    assert not image.exists()
