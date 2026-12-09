import json
from pathlib import Path

from local_ai.application.comfyui_schema_service import ComfyUIWorkflowSchemaService


class FakeComfyUI:
    def object_info(self):
        return {
            "CLIPTextEncode": {
                "display_name": "CLIP Text Encode",
                "category": "conditioning",
                "python_module": "nodes",
                "input": {
                    "required": {
                        "text": ["STRING", {"multiline": True}],
                    }
                },
            }
        }


def test_schema_service_uses_object_info_labels(tmp_path: Path) -> None:
    workflow = {
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": "hello"},
        }
    }
    path = tmp_path / "workflow.json"
    path.write_text(json.dumps(workflow), encoding="utf-8")

    result = ComfyUIWorkflowSchemaService(FakeComfyUI()).inspect(path)

    assert result["nodes"][0]["display_name"] == "CLIP Text Encode"
    assert result["inputs_by_node"]["6"] == [("text · STRING", "text")]


class BrokenComfyUI:
    def object_info(self):
        raise RuntimeError("offline")


def test_schema_service_falls_back_when_comfyui_is_offline(tmp_path: Path) -> None:
    workflow = {
        "9": {
            "class_type": "CustomNode",
            "inputs": {"custom_value": 1},
        }
    }
    path = tmp_path / "workflow.json"
    path.write_text(json.dumps(workflow), encoding="utf-8")

    result = ComfyUIWorkflowSchemaService(BrokenComfyUI()).inspect(path)

    assert result["inputs_by_node"]["9"] == [
        ("custom_value · UNKNOWN", "custom_value")
    ]
    assert "/object_info unavailable" in result["warning"]


def test_combo_options_support_legacy_and_explicit_formats() -> None:
    service = ComfyUIWorkflowSchemaService(FakeComfyUI())

    legacy = [["euler", "dpmpp_2m"]]
    explicit = ["COMBO", {"options": ["normal", "karras"]}]

    assert service._combo_options_from_spec(legacy) == ["euler", "dpmpp_2m"]
    assert service._combo_options_from_spec(explicit) == ["normal", "karras"]
