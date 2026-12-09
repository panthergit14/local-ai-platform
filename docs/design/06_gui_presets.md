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


## 7. Image Generation Workspace

Image Generationタブはフォームを縦に並べる構成ではなく、生成作業に集中できる3ペインWorkspaceとする。

```text
┌──────────────┬──────────────────────────┬──────────────────┐
│ Left         │ Center                   │ Right            │
│ Settings     │ Generated candidates     │ Evaluation       │
│ 30%          │ 50%                      │ 20%              │
├──────────────┼──────────────────────────┼──────────────────┤
│ Preset       │ Large Gallery            │ Selected preview │
│ Character    │ rank/score caption       │ Total score      │
│ Workflow     │                          │ Semantic         │
│ Model        │                          │ Tags             │
│ Resolution   │                          │ Preference       │
│ Prompt       │                          │ Identity         │
│ Seed         │                          │ detected tags    │
│ Best-of-N    │                          │ caption          │
│ weights      │                          │ Approve/Reject   │
└──────────────┴──────────────────────────┴──────────────────┘
```

Gradio Row/Columnの `scale=3 / 5 / 2` を基本とし、各Columnに `min_width` を設定する。
狭いviewportではRowのwrap挙動に任せ、縦積みへ自然にフォールバックする。

### 7.1 Left pane: Generation Controls

左ペインへ以下を集約する。

- Generation Preset
- Character Profile
- Workflow Template
- Checkpoint / Sampler / Scheduler
- Width / Height
- Positive / Negative prompt
- Seed strategy / seed
- Candidate count / Top-k
- Required tags
- Ranking weights
- Generate once
- Best-of-N -> Review

Preset編集項目はAccordionへ格納し、通常生成時の視認性を確保する。

### 7.2 Center pane: Candidate Gallery

Best-of-N実行結果の全候補をrank順にGallery表示する。

各caption:

```text
#<rank>  total=<score>  [REVIEW]
```

top-kとしてReviewへコピーされた候補には `[REVIEW]` を付与する。

Galleryの選択indexをranked recordと対応させ、右ペインを更新する。

### 7.3 Right pane: Evaluation / Review

選択候補について以下を表示する。

- large preview
- rank
- total score
- semantic score
- tag score
- preference score
- identity score
- generated/detected tags
- review caption/tags

scoreはDataframeで表示し、比較しやすくする。

Review操作:

- Approve -> gold
- Reject

Review操作はBest-of-Nでtop-kに選ばれ `review_path` を持つ候補に対して実行する。
top-k外候補を選択した場合は明示メッセージを返す。

### 7.4 Application boundary

UI側でrank計算をしない。

```text
BestOfNService
 -> ranked records
 -> GuiBackend workspace representation
 -> Gallery / Score Table / Review actions
```

GuiBackendはGUI用に以下を整形する。

- gallery items
- evaluation rows
- selected candidate details

Composite scoreの計算自体は従来通りApplication Serviceに保持する。

### 7.5 Acceptance Criteria

- Image Generationが3ペインWorkspaceになる
- Left paneに生成設定を集約する
- Centerに全Best-of-N候補を大きく表示する
- Gallery選択でRight paneが更新される
- 4評価軸とtotal scoreを表形式で確認できる
- detected tagsを確認できる
- top-k候補をWorkspaceからApprove/Rejectできる
- Preset Save/Update機能を維持する
- single generationを維持する
- Generation Queue / Asset Setからの実行を壊さない
- 狭いviewportでレイアウトがwrapする
- CIが成功する
