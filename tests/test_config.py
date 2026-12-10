from pathlib import Path

from local_ai.infrastructure.config import (
    load_config,
    training_profile_args,
    training_profile_script,
)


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



def test_training_profile_resolves_script_and_args() -> None:
    config = {
        "training": {
            "extra_args": ["--sdpa"],
            "default_profile": "domain",
            "profiles": {
                "domain": {
                    "script": "sdxl_train_network.py",
                    "extra_args": ["--network_dim", "64"],
                }
            },
        }
    }

    assert training_profile_script(config) == "sdxl_train_network.py"
    assert training_profile_args(config) == (
        "--sdpa",
        "--network_dim",
        "64",
    )
