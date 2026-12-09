from local_ai.application.collect_service import safe_slug


def test_safe_slug_replaces_spaces() -> None:
    assert safe_slug("ancient greek exomis") == "ancient_greek_exomis"


def test_safe_slug_never_returns_empty() -> None:
    assert safe_slug("///") == "collection"
