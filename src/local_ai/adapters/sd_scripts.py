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
        use_accelerate: bool = True,
        num_cpu_threads_per_process: int = 4,
        workdir: Path | None = None,
    ) -> None:
        self.root = root
        self.python_command = python_command
        self.script_name = script_name
        self.use_accelerate = use_accelerate
        self.num_cpu_threads_per_process = max(
            1,
            int(num_cpu_threads_per_process),
        )
        self.workdir = workdir or Path.cwd()

    def exists(self) -> bool:
        return (self.root / self.script_name).exists()

    def run(self, request: TrainingRequest) -> int:
        script = (self.root / self.script_name).resolve()
        if not script.exists():
            raise FileNotFoundError(
                f"sd-scripts {self.script_name} not found under {self.root}"
            )

        if self.use_accelerate:
            command = [
                self.python_command,
                "-m",
                "accelerate.commands.launch",
                "--num_processes",
                "1",
                "--num_machines",
                "1",
                "--mixed_precision",
                request.mixed_precision,
                "--dynamo_backend",
                "no",
                "--num_cpu_threads_per_process",
                str(self.num_cpu_threads_per_process),
                str(script),
            ]
        else:
            command = [self.python_command, str(script)]

        command.extend(
            [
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
        )
        if request.base_model:
            command.extend(
                ["--pretrained_model_name_or_path", request.base_model]
            )
        command.extend(request.extra_args)

        request.output_dir.mkdir(parents=True, exist_ok=True)
        completed = subprocess.run(
            command,
            cwd=self.workdir,
            check=False,
        )
        return completed.returncode
