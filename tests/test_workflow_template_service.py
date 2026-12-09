import json
from pathlib import Path

from local_ai.application.workflow_template_service import WorkflowTemplateService
from local_ai.infrastructure.workflow_template_store import WorkflowTemplateStore


def _workflow(path: Path) -> None:
    payload = {
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": 1,
                "sampler_name": "euler",
                "scheduler": "normal",
                "positive": ["6", 0],
                "negative": ["7", 0],
                "model": ["8", 0],
            },
        },
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": "old positive"},
        },
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": "old negative"},
        },
        "4": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": "base.safetensors"},
        },
        "5": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": 512, "height": 512, "batch_size": 1},
        },
        "8": {
            "class_type": "LoraLoader",
            "inputs": {
                "lora_name": "old.safetensors",
                "strength_model": 1.0,
                "strength_clip": 1.0,
            },
        },
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_workflow_template_detects_and_renders(tmp_path: Path) -> None:
    source = tmp_path / "workflow.json"
    _workflow(source)
    service = WorkflowTemplateService(
        WorkflowTemplateStore(tmp_path / "templates")
    )

    inspected = service.inspect(source)
    assert inspected["bindings"]["positive_prompt"]["node_id"] == "6"
    assert inspected["bindings"]["negative_prompt"]["node_id"] == "7"
    assert inspected["bindings"]["seed"]["node_id"] == "3"
    assert inspected["bindings"]["lora_name"]["node_id"] == "8"
    assert inspected["bindings"]["checkpoint_name"]["node_id"] == "4"
    assert inspected["bindings"]["sampler_name"]["node_id"] == "3"
    assert inspected["bindings"]["scheduler"]["node_id"] == "3"
    assert inspected["bindings"]["width"]["node_id"] == "5"
    assert inspected["bindings"]["height"]["node_id"] == "5"

    template = service.save(
        name="test",
        workflow_path=source,
        bindings=inspected["bindings"],
    )
    rendered = service.render(
        template["template_id"],
        positive_prompt="new positive",
        negative_prompt="new negative",
        seed=42,
        lora_name="hero.safetensors",
        lora_strength_model=0.8,
        lora_strength_clip=0.7,
        checkpoint_name="new-base.safetensors",
        sampler_name="dpmpp_2m",
        scheduler="karras",
        width=832,
        height=1216,
    )

    assert rendered["6"]["inputs"]["text"] == "new positive"
    assert rendered["7"]["inputs"]["text"] == "new negative"
    assert rendered["3"]["inputs"]["seed"] == 42
    assert rendered["8"]["inputs"]["lora_name"] == "hero.safetensors"
    assert rendered["4"]["inputs"]["ckpt_name"] == "new-base.safetensors"
    assert rendered["3"]["inputs"]["sampler_name"] == "dpmpp_2m"
    assert rendered["3"]["inputs"]["scheduler"] == "karras"
    assert rendered["5"]["inputs"]["width"] == 832
    assert rendered["5"]["inputs"]["height"] == 1216
