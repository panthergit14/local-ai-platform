from pathlib import Path

from local_ai.infrastructure.config import load_config


def test_local_config_deep_merges_example_defaults(
    tmp_path: Path,
    monkeypatch,
) -> None:
    (tmp_path / "config.example.yaml").write_text(
        """
semantic_filter:
  batch_size: 32
  enable_tf32: true
writer:
  base_url: http://example-default
  model: default-model
image:
  base_url: http://image-default
""".strip(),
        encoding="utf-8",
    )
    (tmp_path / "config.yaml").write_text(
        """
semantic_filter:
  batch_size: 16
writer:
  model: local-model
""".strip(),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    config = load_config()

    assert config["semantic_filter"]["batch_size"] == 16
    assert config["semantic_filter"]["enable_tf32"] is True
    assert config["writer"]["model"] == "local-model"
    assert config["writer"]["base_url"] == "http://example-default"
    assert config["image"]["base_url"] == "http://image-default"
