# 詳細設計 06: GUI / Generation Presets

## 1. GUI

Gradio Blocks/Tabsを利用する。

主要タブ:

- Dashboard
- Characters
- Workflow Templates
- Writer
- Image Generation
- Image Collection
- Text Collection
- Dataset / Review
- Training

UI callbackはGuiBackendを通してApplication Serviceを呼ぶ。

## 2. Generation Preset

```text
data/generation_presets/<preset_id>.json
```

保存:

- name
- category
- tags
- purpose
- character_id
- workflow_template_id
- checkpoint/sampler/scheduler
- width/height
- positive/negative追加prompt
- seed strategy/seed
- candidate count/top-k
- required tags
- 4 ranking weights

Character LoRAはPresetへ複製せずCharacter Profileを正本とする。

## 3. Preset Load

Presetを選ぶとImage Generationの各項目へ展開する。
展開後の手動編集はPresetを自動更新しない。

## 4. Preset分類

- category: 大分類。例 portrait / face / sprite / background
- purpose: 用途。例 normal / battle / walk
- tags: 横断検索用任意タグ

GUIではcategory/purpose/tagで候補を絞れる構造とする。

## 5. 次の責務

複数Presetの順次実行は `07_generation_queue.md` に定義する。
