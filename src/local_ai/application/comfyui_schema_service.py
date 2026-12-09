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
        input_metadata_by_node: dict[str, dict[str, dict]] = {}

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

            metadata_map = self._input_metadata(metadata)
            choices = []
            for input_name in node.get("inputs", {}).keys():
                input_info = metadata_map.get(
                    str(input_name),
                    {"type": "UNKNOWN", "options": []},
                )
                choices.append(
                    (
                        f"{input_name} · {input_info['type']}",
                        str(input_name),
                    )
                )
            inputs_by_node[str(node_id)] = choices
            input_metadata_by_node[str(node_id)] = metadata_map

        nodes.sort(key=lambda item: self._node_sort_key(item["node_id"]))
        return {
            "nodes": nodes,
            "inputs_by_node": inputs_by_node,
            "input_metadata_by_node": input_metadata_by_node,
            "warning": warning,
        }

    def input_choices(
        self,
        workflow_path: Path,
        node_id: str | None,
    ) -> list[tuple[str, str]]:
        if not node_id:
            return []
        return self.inspect(workflow_path)["inputs_by_node"].get(str(node_id), [])

    def combo_options(
        self,
        workflow_path: Path,
        node_id: str | None,
        input_name: str | None,
    ) -> list[str]:
        if not node_id or not input_name:
            return []
        inspected = self.inspect(workflow_path)
        node_meta = inspected["input_metadata_by_node"].get(str(node_id), {})
        return list(node_meta.get(str(input_name), {}).get("options", []))

    def global_combo_options(self, input_name: str) -> list[str]:
        """Collect COMBO values across all registered node classes."""
        object_info = self.comfyui.object_info()
        options: set[str] = set()
        for metadata in object_info.values():
            input_meta = self._input_metadata(metadata)
            options.update(input_meta.get(input_name, {}).get("options", []))
        return sorted(options, key=str.lower)

    @classmethod
    def _input_metadata(cls, metadata: dict) -> dict[str, dict]:
        result: dict[str, dict] = {}
        input_section = metadata.get("input", {}) if isinstance(metadata, dict) else {}
        for group in ("required", "optional"):
            values = input_section.get(group, {})
            if not isinstance(values, dict):
                continue
            for name, spec in values.items():
                result[str(name)] = {
                    "type": cls._type_label(spec),
                    "options": cls._combo_options_from_spec(spec),
                }
        return result

    @classmethod
    def _type_label(cls, spec) -> str:
        options = cls._combo_options_from_spec(spec)
        if options:
            return "COMBO"
        if isinstance(spec, (list, tuple)) and spec:
            return str(spec[0])
        return str(spec) if spec else "UNKNOWN"

    @staticmethod
    def _combo_options_from_spec(spec) -> list[str]:
        """Normalize legacy and explicit COMBO definitions."""
        if not isinstance(spec, (list, tuple)) or not spec:
            return []

        head = spec[0]

        if isinstance(head, list):
            return [str(value) for value in head]

        if str(head) == "COMBO" and len(spec) > 1 and isinstance(spec[1], dict):
            options = spec[1].get("options", [])
            if isinstance(options, list):
                return [str(value) for value in options]

        return []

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
