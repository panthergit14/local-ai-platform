from __future__ import annotations

from pathlib import Path
import subprocess

from local_ai.domain.models import TrainingRequest


class SdScriptsAdapter:
    """Subprocess adapter for kohya-ss/sd-scripts."""

    def __init__(
        self,
        root: Path,
        python_command: str = "python",
        script_name: str = "train_network.py",
    ) -> None:
        self.root = root
        self.python_command = python_command
        self.script_name = script_name

    def exists(self) -> bool:
        return (self.root / self.script_name).exists()

    def run(self, request: TrainingRequest) -> int:
        script = self.root / self.script_name
        if not script.exists():
            raise FileNotFoundError(
                f"sd-scripts {self.script_name} not found under {self.root}"
            )

        command = [
            self.python_command,
            str(script),
            "--dataset_config",
            str(request.dataset_config),
            "--output_dir",
            str(request.output_dir),
            "--output_name",
            request.output_name,
            "--network_module",
            "networks.lora",
            "--mixed_precision",
            request.mixed_precision,
            "--save_model_as",
            "safetensors",
        ]
        if request.base_model:
            command.extend(
                ["--pretrained_model_name_or_path", request.base_model]
            )
        command.extend(request.extra_args)

        request.output_dir.mkdir(parents=True, exist_ok=True)
        completed = subprocess.run(command, cwd=self.root, check=False)
        return completed.returncode
