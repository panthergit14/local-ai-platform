from __future__ import annotations

from pathlib import Path
import json

from local_ai.adapters.comfyui import ComfyUIAdapter


class ComfyUIWorkflowSchemaService:
    """Combine a ComfyUI API workflow with live /object_info metadata."""

    def __init__(self, comfyui: ComfyUIAdapter) -> None:
        self.comfyui = comfyui

    def inspect(self, workflow_path: Path) -> dict:
        workflow = self._load_workflow(workflow_path)
        warning = ""
        try:
            object_info = self.comfyui.object_info()
        except Exception as exc:
            object_info = {}
            warning = f"/object_info unavailable: {exc}"

        nodes = []
        inputs_by_node: dict[str, list[tuple[str, str]]] = {}

        for node_id, node in workflow.items():
            class_type = str(node.get("class_type", ""))
            metadata = object_info.get(class_type, {})
            display_name = str(metadata.get("display_name") or class_type or "Unknown")
            category = str(metadata.get("category") or "")
            python_module = str(metadata.get("python_module") or "")

            node_label = f"{node_id} · {display_name} [{class_type}]"
            nodes.append(
                {
                    "node_id": str(node_id),
                    "label": node_label,
                    "class_type": class_type,
                    "display_name": display_name,
                    "category": category,
                    "python_module": python_module,
                    "deprecated": bool(metadata.get("deprecated", False)),
                    "experimental": bool(metadata.get("experimental", False)),
                }
            )

            type_map = self._input_types(metadata)
            choices = []
            for input_name in node.get("inputs", {}).keys():
                input_type = type_map.get(input_name, "UNKNOWN")
                choices.append(
                    (f"{input_name} · {input_type}", str(input_name))
                )
            inputs_by_node[str(node_id)] = choices

        nodes.sort(key=lambda item: self._node_sort_key(item["node_id"]))
        return {
            "nodes": nodes,
            "inputs_by_node": inputs_by_node,
            "warning": warning,
        }

    def input_choices(self, workflow_path: Path, node_id: str | None) -> list[tuple[str, str]]:
        if not node_id:
            return []
        return self.inspect(workflow_path)["inputs_by_node"].get(str(node_id), [])

    @staticmethod
    def _input_types(metadata: dict) -> dict[str, str]:
        result: dict[str, str] = {}
        input_section = metadata.get("input", {}) if isinstance(metadata, dict) else {}
        for group in ("required", "optional"):
            values = input_section.get(group, {})
            if not isinstance(values, dict):
                continue
            for name, spec in values.items():
                result[str(name)] = ComfyUIWorkflowSchemaService._type_label(spec)
        return result

    @staticmethod
    def _type_label(spec) -> str:
        if isinstance(spec, list) and spec:
            head = spec[0]
            if isinstance(head, list):
                return "COMBO"
            return str(head)
        if isinstance(spec, tuple) and spec:
            return str(spec[0])
        return str(spec) if spec else "UNKNOWN"

    @staticmethod
    def _load_workflow(path: Path) -> dict:
        payload = json.loads(path.read_text(encoding="utf-8"))
        workflow = payload.get("prompt", payload) if isinstance(payload, dict) else payload
        if not isinstance(workflow, dict):
            raise ValueError("Workflow must be an API-format JSON object.")
        return workflow

    @staticmethod
    def _node_sort_key(node_id: str):
        try:
            return (0, int(node_id))
        except ValueError:
            return (1, node_id)
