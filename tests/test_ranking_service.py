from pathlib import Path

from local_ai.application.ranking_service import CompositeRankingService


class FakeSemantic:
    def score(self, image_path: Path, text: str) -> float:
        return 0.9 if image_path.name == "good.png" else 0.2


class FakeTagger:
    def tag(self, image_path: Path) -> list[str]:
        return ["blue hair", "1girl"] if image_path.name == "good.png" else ["1boy"]


class FakePreference:
    def score(self, image_path: Path) -> float:
        return 0.8 if image_path.name == "good.png" else 0.4


def test_composite_ranking_orders_best_candidate_first(tmp_path: Path) -> None:
    good = tmp_path / "good.png"
    bad = tmp_path / "bad.png"
    good.touch()
    bad.touch()

    service = CompositeRankingService(
        semantic=FakeSemantic(),
        tagger=FakeTagger(),
        preference=FakePreference(),
    )
    ranked = service.rank(
        [bad, good],
        "female archer",
        required_tags=["blue hair", "1girl"],
    )

    assert ranked[0]["image_path"].endswith("good.png")
    assert ranked[0]["rank"] == 1
