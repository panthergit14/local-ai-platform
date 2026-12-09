from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import json
import secrets

from local_ai.infrastructure.workflow_template_store import WorkflowTemplateStore


BINDING_KEYS = (
    "positive_prompt",
    "negative_prompt",
    "seed",
    "lora_name",
    "lora_strength_model",
    "lora_strength_clip",
    "checkpoint_name",
    "sampler_name",
    "scheduler",
    "width",
    "height",
)


class WorkflowTemplateService:
    """Inspect, persist and render ComfyUI API-format workflows."""

    def __init__(self, store: WorkflowTemplateStore) -> None:
        self.store = store

    def inspect(self, workflow_path: Path) -> dict:
        workflow = self._load_api_workflow(workflow_path)
        bindings = {key: None for key in BINDING_KEYS}

        sampler = self._find_sampler(workflow)
        if sampler:
            sampler_id, sampler_node = sampler
            inputs = sampler_node.get("inputs", {})

            seed_value = inputs.get("seed")
            if not isinstance(seed_value, list) and "seed" in inputs:
                bindings["seed"] = {"node_id": sampler_id, "input_name": "seed"}
            if "sampler_name" in inputs:
                bindings["sampler_name"] = {
                    "node_id": sampler_id,
                    "input_name": "sampler_name",
                }
            if "scheduler" in inputs:
                bindings["scheduler"] = {
                    "node_id": sampler_id,
                    "input_name": "scheduler",
                }

            for key, binding_name in (
                ("positive", "positive_prompt"),
                ("negative", "negative_prompt"),
            ):
                ref = inputs.get(key)
                if (
                    isinstance(ref, list)
                    and len(ref) >= 1
                    and str(ref[0]) in workflow
                ):
                    target_id = str(ref[0])
                    target = workflow[target_id]
                    if "text" in target.get("inputs", {}):
                        bindings[binding_name] = {
                            "node_id": target_id,
                            "input_name": "text",
                        }

        latent = self._find_resolution_node(workflow)
        if latent:
            latent_id, latent_node = latent
            latent_inputs = latent_node.get("inputs", {})
            if "width" in latent_inputs:
                bindings["width"] = {
                    "node_id": latent_id,
                    "input_name": "width",
                }
            if "height" in latent_inputs:
                bindings["height"] = {
                    "node_id": latent_id,
                    "input_name": "height",
                }

        checkpoint = self._find_checkpoint_loader(workflow)
        if checkpoint:
            checkpoint_id, checkpoint_node = checkpoint
            if "ckpt_name" in checkpoint_node.get("inputs", {}):
                bindings["checkpoint_name"] = {
                    "node_id": checkpoint_id,
                    "input_name": "ckpt_name",
                }

        lora = self._find_lora_loader(workflow)
        if lora:
            node_id, node = lora
            inputs = node.get("inputs", {})
            for input_name, binding_name in (
                ("lora_name", "lora_name"),
                ("strength_model", "lora_strength_model"),
                ("strength_clip", "lora_strength_clip"),
            ):
                if input_name in inputs:
                    bindings[binding_name] = {
                        "node_id": node_id,
                        "input_name": input_name,
                    }

        nodes = [
            {
                "node_id": node_id,
                "class_type": node.get("class_type", ""),
                "inputs": sorted(node.get("inputs", {}).keys()),
            }
            for node_id, node in workflow.items()
            if isinstance(node, dict)
        ]
        return {"bindings": bindings, "nodes": nodes}

    def save(
        self,
        *,
        name: str,
        workflow_path: Path,
        bindings: dict,
        template_id: str | None = None,
    ) -> dict:
        self._load_api_workflow(workflow_path)
        self._validate_bindings(self._load_api_workflow(workflow_path), bindings)
        return self.store.upsert(
            name=name,
            workflow_path=workflow_path,
            bindings=bindings,
            template_id=template_id,
        )

    def render(
        self,
        template_id: str,
        *,
        positive_prompt: str = "",
        negative_prompt: str = "",
        seed: int | None = None,
        lora_name: str = "",
        lora_strength_model: float | None = None,
        lora_strength_clip: float | None = None,
        checkpoint_name: str = "",
        sampler_name: str = "",
        scheduler: str = "",
        width: int | None = None,
        height: int | None = None,
    ) -> dict:
        template = self.store.get(template_id)
        if template is None:
            raise KeyError(f"Unknown workflow template: {template_id}")
        workflow = deepcopy(self.store.workflow(template_id))
        bindings = template.get("bindings", {})
        values = {
            "positive_prompt": positive_prompt,
            "negative_prompt": negative_prompt,
            "seed": seed,
            "lora_name": lora_name,
            "lora_strength_model": lora_strength_model,
            "lora_strength_clip": lora_strength_clip,
            "checkpoint_name": checkpoint_name,
            "sampler_name": sampler_name,
            "scheduler": scheduler,
            "width": width,
            "height": height,
        }

        for key, value in values.items():
            binding = bindings.get(key)
            if not binding or value in (None, ""):
                continue
            node_id = str(binding["node_id"])
            input_name = str(binding["input_name"])
            if node_id not in workflow:
                raise KeyError(f"Bound node no longer exists: {node_id}")
            inputs = workflow[node_id].setdefault("inputs", {})
            if input_name not in inputs:
                raise KeyError(
                    f"Bound input no longer exists: node {node_id} / {input_name}"
                )
            inputs[input_name] = value

        return workflow

    def render_many(
        self,
        template_id: str,
        *,
        count: int,
        positive_prompt: str = "",
        negative_prompt: str = "",
        seed_strategy: str = "random",
        seed: int | None = None,
        lora_name: str = "",
        lora_strength_model: float | None = None,
        lora_strength_clip: float | None = None,
        checkpoint_name: str = "",
        sampler_name: str = "",
        scheduler: str = "",
        width: int | None = None,
        height: int | None = None,
    ) -> list[dict]:
        if count <= 0:
            raise ValueError("count must be positive.")
        workflows: list[dict] = []
        base_seed = seed if seed is not None else secrets.randbits(63)

        for index in range(count):
            if seed_strategy == "fixed":
                candidate_seed = base_seed
            elif seed_strategy == "increment":
                candidate_seed = base_seed + index
            elif seed_strategy == "random":
                candidate_seed = secrets.randbits(63)
            else:
                raise ValueError(
                    "seed_strategy must be one of: random, fixed, increment"
                )

            workflows.append(
                self.render(
                    template_id,
                    positive_prompt=positive_prompt,
                    negative_prompt=negative_prompt,
                    seed=candidate_seed,
                    lora_name=lora_name,
                    lora_strength_model=lora_strength_model,
                    lora_strength_clip=lora_strength_clip,
                    checkpoint_name=checkpoint_name,
                    sampler_name=sampler_name,
                    scheduler=scheduler,
                    width=width,
                    height=height,
                )
            )
        return workflows

    @staticmethod
    def _load_api_workflow(path: Path) -> dict:
        payload = json.loads(path.read_text(encoding="utf-8"))
        workflow = payload.get("prompt") if isinstance(payload, dict) else None
        if isinstance(workflow, dict):
            payload = workflow
        if not isinstance(payload, dict) or not payload:
            raise ValueError("Workflow must be a non-empty API-format JSON object.")
        for node_id, node in payload.items():
            if not isinstance(node, dict) or "inputs" not in node:
                raise ValueError(
                    f"Node {node_id} is not in ComfyUI API workflow format."
                )
        return payload

    @staticmethod
    def _find_sampler(workflow: dict):
        for node_id, node in workflow.items():
            class_type = str(node.get("class_type", "")).lower()
            if "ksampler" in class_type:
                return str(node_id), node
        return None

    @staticmethod
    def _find_resolution_node(workflow: dict):
        for node_id, node in workflow.items():
            class_type = str(node.get("class_type", "")).lower()
            inputs = node.get("inputs", {})
            if "latent" in class_type and "width" in inputs and "height" in inputs:
                return str(node_id), node
        return None

    @staticmethod
    def _find_checkpoint_loader(workflow: dict):
        for node_id, node in workflow.items():
            normalized = str(node.get("class_type", "")).lower().replace("_", "")
            if "checkpointloader" in normalized:
                return str(node_id), node
        return None

    @staticmethod
    def _find_lora_loader(workflow: dict):
        for node_id, node in workflow.items():
            normalized = str(node.get("class_type", "")).lower().replace("_", "")
            if "loraloader" in normalized:
                return str(node_id), node
        return None

    @staticmethod
    def _validate_bindings(workflow: dict, bindings: dict) -> None:
        for key, binding in bindings.items():
            if key not in BINDING_KEYS or not binding:
                continue
            node_id = str(binding.get("node_id", ""))
            input_name = str(binding.get("input_name", ""))
            if node_id not in workflow:
                raise KeyError(f"Unknown node in binding {key}: {node_id}")
            if input_name not in workflow[node_id].get("inputs", {}):
                raise KeyError(
                    f"Unknown input in binding {key}: {node_id}/{input_name}"
                )
