# 詳細設計 06: GUI / Generation Presets

## 1. GUI

Gradio Blocks/Tabsを利用する。

主要タブ:

- Dashboard
- Characters
- Workflow Templates
- Writer
- Image Generation
- Asset Sets
- Generation Queue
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

## 5. Asset Set連携

Presetの順序付き再利用は `09_asset_sets.md` に定義する。

GUIではAsset Setsタブから:

- Bundle作成/更新
- Preset追加
- Move Up / Move Down
- Remove
- Add Asset Set to Queue

を操作する。

## 6. Queue責務

複数Presetの実行状態管理は `07_generation_queue.md` に定義する。
