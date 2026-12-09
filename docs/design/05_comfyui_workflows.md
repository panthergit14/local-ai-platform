# 詳細設計 05: ComfyUI Workflow Templates

## 1. API Workflow

ComfyUI API-format Workflowを保存し、実行前deep copyへ値を注入する。
元Workflowは変更しない。

## 2. Binding

semantic binding:

- positive_prompt
- negative_prompt
- seed
- lora_name
- lora_strength_model
- lora_strength_clip
- checkpoint_name
- sampler_name
- scheduler
- width
- height

bindingは `node_id + input_name`。

## 3. Auto Detect

標準Workflow:

- KSampler -> seed / sampler_name / scheduler
- KSampler positive/negative参照先CLIPTextEncode -> text
- LoraLoader -> lora_name / strength_model / strength_clip
- CheckpointLoader* -> ckpt_name
- Latent node with width/height -> width / height

## 4. /object_info

ComfyUI `GET /object_info` を使い:

- node display name
- category
- module
- required/optional input
- input type
- COMBO options

をGUI候補へ反映する。

ComfyUI停止中はWorkflow JSON由来情報へfallbackする。

## 5. COMBO

legacy list形式と `COMBO + options` の双方を正規化する。

利用例:

- LoRA
- checkpoint
- sampler
- scheduler

## 6. Seed

- random
- fixed
- increment

Best-of-N既定はrandom。
