# local-ai-platform

ローカル環境で **収集・整理・学習管理 / 文章生成 / 画像生成** を分離して扱うための基盤です。

設計文書:

- [全体設計](docs/00_overall_design.md)
- [詳細設計](docs/01_detailed_design.md)
- [ADR](docs/adr/README.md)

## Architecture

```text
CLI
 |
 +-- Collector / Dataset Preparation
 |    +-- Openverse
 |    +-- pHash dedup
 |    +-- OpenCLIP semantic filter
 |    +-- WD Tagger
 |    +-- Transformers captioner
 |
 +-- Writer
 |    +-- Ollama chat
 |    +-- local RAG
 |         +-- Ollama embeddings
 |         +-- SQLite vector store
 |
 +-- Image
 |    +-- ComfyUI
 |
 +-- Trainer
      +-- sd-scripts
```

## Integrated GUI

日常操作はCLIを逐次実行せず、統合GUIから行えます。

```bash
pip install -r requirements-ui.txt
pip install -r requirements-ml.txt
local-ai gui
```

既定ではローカルホストのみで起動します。

GUI tabs:

- Dashboard
- Characters
- Writer
- Image Generation
- Image Collection
- Text Collection
- Dataset / Review
- Training

### Character Profiles

任意のキャラクターについて以下を保存できます。

- 名前
- 設定 / description
- generation prompt
- negative prompt
- notes
- 複数のreference images

保存先:

```text
data/characters/<character_id>/
  profile.json
  references/
```

Best-of-NでCharacter Profileを選択した場合、reference画像群からCharacter Identity Scoreを計算し、ランキングへ加えます。

## Core setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp config.example.yaml config.yaml
```

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
Copy-Item config.example.yaml config.yaml
```

画像の意味判定・タグ・キャプションを使う場合:

```bash
pip install -r requirements-ml.txt
```

Ollama側では文章モデルとembeddingモデルを用意します。初期設定例:

```bash
ollama pull qwen3:8b
ollama pull qwen3-embedding:0.6b
```

## Basic commands

状態確認:

```bash
local-ai doctor
```

通常の文章生成:

```bash
local-ai write "古代ギリシャ風RPGの港町イベント案を3つ"
```

画像候補収集:

```bash
local-ai collect "ancient greek exomis" --limit 30
```

## Dataset preparation

重複排除:

```bash
local-ai dedup datasets/raw/ancient_greek_exomis
```

OpenCLIPによる意味フィルタ:

```bash
local-ai semantic-filter \
  datasets/raw/ancient_greek_exomis \
  "ancient greek one shoulder exomis clothing"
```

WD Taggerによるsidecarタグ生成:

```bash
local-ai tag datasets/raw/ancient_greek_exomis
```

自然文caption:

```bash
local-ai caption datasets/raw/ancient_greek_exomis --append
```

重複排除 -> 意味判定 -> タグ生成をまとめて実行:

```bash
local-ai prepare \
  datasets/raw/ancient_greek_exomis \
  "ancient greek one shoulder exomis clothing"
```

自然文captionも加える場合:

```bash
local-ai prepare \
  datasets/raw/ancient_greek_exomis \
  "ancient greek one shoulder exomis clothing" \
  --caption
```

自動処理済み候補をreviewへ移動:

```bash
local-ai review datasets/raw/ancient_greek_exomis
```

既存metadataと実ファイル配置を再同期:

```bash
local-ai metadata-sync
```

人間確認用のローカルReview UI:

```bash
pip install -r requirements-ui.txt
local-ai review-ui
```

Review UIでは画像を選択し、caption/tagsを編集したうえで **Approve -> gold** または **Reject** を明示的に実行します。

## Dataset policy

```text
raw
 |
 +-- automatic preparation
 |
 v
review
 |
 +-- human confirmation
 |
 v
gold

rejected
  +-- duplicates
  +-- semantic
  +-- corrupted / invalid
```

**自動処理だけでgoldへ昇格しません。**

## Local RAG

RPG設定やキャラクター設定などをMarkdown/TXTで用意します。

例:

```text
knowledge/
├── characters/
│   ├── vera.md
│   └── agnes.md
├── story/
└── systems/
```

インデックス作成:

```bash
local-ai rag-index knowledge/
```

質問:

```bash
local-ai rag-ask "ヴェーラの加入経緯は？"
```

検索件数指定:

```bash
local-ai rag-ask "神性顕現についてまとめて" --top-k 8
```

初期RAGは追加サーバーを必要としないSQLite方式です。将来のChroma/Qdrant等への交換は `VectorStorePort` のAdapter追加で行います。

## ComfyUI

API-format Workflow送信:

```bash
local-ai image workflows/example_api.json
```

## LoRA training

`sd-scripts` を `external/sd-scripts` に配置するか、`config.yaml` のpathを変更します。

```bash
local-ai train \
  training/configs/example.toml \
  --base-model /path/to/model.safetensors
```

各学習はSQLiteのRun Registryへ記録されます。

```bash
local-ai runs
local-ai run-show <run_id>
```

保存項目:
- run id
- queued/running/succeeded/failed
- dataset config
- base model
- output
- start/finish time
- exit code

## Generated image evaluation

既存の生成画像フォルダをOpenCLIPで評価:

```bash
local-ai evaluate-generated \
  outputs/comfyui/latest \
  "ancient greek female archer, blue hair"
```

閾値指定:

```bash
local-ai evaluate-generated \
  outputs/comfyui/latest \
  "ancient greek female archer, blue hair" \
  --threshold 0.65
```

ComfyUI Workflowを送信し、指定フォルダに新しく現れた画像を検知してそのまま評価:

```bash
local-ai generate-evaluate \
  workflows/private/vera_api.json \
  /path/to/ComfyUI/output \
  "Vera, ancient greek female archer, sapphire blue hair"
```

評価結果は `outputs/evaluations/*.jsonl` に保存されます。
自動評価は候補絞り込み用であり、gold昇格は行いません。

## Configuration

主な変更箇所は `config.yaml`。

- Collector件数/最低解像度
- pHash threshold
- OpenCLIP model / threshold
- WD Tagger model / threshold
- Caption model
- Ollama writer model
- Ollama embedding model
- RAG chunk size / top-k
- ComfyUI URL
- generated image evaluation threshold
- Review UI host / port
- SQLite training run database
- evaluation manifest output
- sd-scripts path

設定例は `config.example.yaml` を参照してください。

## Local-only artifacts

以下はGit管理しません。

- model weights
- LoRA outputs
- collected image datasets
- generated images
- private knowledge files
- SQLite RAG database
- SQLite training-run database
- evaluation manifests
- secrets
- local config

## Current implementation status

### Phase 1

- [x] Openverse collection
- [x] provenance metadata
- [x] image validation
- [x] pHash dedup
- [x] Ollama writer
- [x] ComfyUI API
- [x] sd-scripts wrapper

### Phase 2

- [x] OpenCLIP semantic filtering
- [x] WD Tagger
- [x] Transformers image captioning
- [x] review promotion
- [x] Ollama embeddings
- [x] SQLite local RAG
- [x] rag-index / rag-ask CLI

### Phase 3

- [x] metadata path/status synchronization
- [x] metadata reconciliation command
- [x] interactive Gradio review UI
- [x] caption editing + explicit approve/reject
- [x] SQLite training-run registry
- [x] runs / run-show CLI
- [x] generated-image OpenCLIP evaluation
- [x] ComfyUI submit -> new output detection -> evaluation loop

### Phase 4

- [x] best-of-N ComfyUI generation
- [x] OpenCLIP prompt relevance ranking
- [x] WD Tagger required-tag score
- [x] human-review preference centroid score
- [x] weighted composite ranking
- [x] top-k only copied into review
- [x] approve/reject feedback SQLite store
- [x] feedback-stats CLI

### Phase 5

- [x] generic Character Profiles
- [x] multiple reference-image registration
- [x] Character Identity Score
- [x] identity-aware Best-of-N ranking
- [x] integrated Gradio GUI
- [x] GUI Writer
- [x] GUI Image Generation / Best-of-N
- [x] GUI Image Collection
- [x] GUI Web Text Collection
- [x] GUI Dataset Review
- [x] GUI Training / Run history

### Next

- RAG source citation formatting
- incremental RAG index hashing
- metadata schema migration tooling
- reference-image similarity evaluation
- cached preference embeddings
- best-of-N seed/workflow templating
- automatic LoRA retraining proposal generation


## Best-of-N generation

同じWorkflowを複数回生成し、複合評価で上位だけをReviewへ送れます。

```bash
local-ai best-of-n \
  workflows/private/vera_api.json \
  /path/to/ComfyUI/output \
  "Vera, ancient greek female archer, sapphire blue hair" \
  --count 16 \
  --top-k 4 \
  --required-tag "blue hair" \
  --required-tag "1girl"
```

初期の複合スコア:

```text
total =
  semantic_weight * OpenCLIP prompt relevance
+ tag_weight * required-tag match
+ preference_weight * human-review preference
```

重みは `config.yaml -> image.best_of_n` で変更できます。

### Human preference feedback

Review UIでApprove/Rejectした履歴は `data/feedback.sqlite3` に記録されます。

```bash
local-ai feedback-stats
```

Preference scoreはApprove画像とReject画像のOpenCLIP image embedding centroidとの差から計算します。
履歴がまだない場合は中立値として扱います。

重要なルール:

```text
automatic ranking -> review candidate
human approve      -> gold
gold               -> training data
```

高スコアという理由だけで自動的にgoldや再学習データへ入れることはありません。


## Character Identity Score

Character Profileにreference画像がある場合、OpenCLIP image embeddingを使って参照画像群のcentroidを作り、候補画像とのcosine similarityをIdentity Scoreとして利用します。

```text
score =
 semantic relevance
 + required tags
 + human preference
 + character identity
```

これは顔認証ではなく、**登録したキャラクター基準画像全体との視覚的・意味的な近さを候補順位付けに使うもの**です。

CLIでもCharacter指定が可能です。

```bash
local-ai best-of-n \
  workflows/private/character_api.json \
  /path/to/ComfyUI/output \
  "ancient greek female archer" \
  --character my_character \
  --count 16 \
  --top-k 4
```

## Web text collection

GUIのText CollectionタブではURLを1行ずつ入力し、本文をMarkdownとして `knowledge/collected/` に保存できます。必要なら保存直後にRAG indexも更新できます。

各Markdownには元URLと収集日時を残します。


## ComfyUI Workflow Templates

ComfyUIのAPI-format WorkflowをGUIで一度登録すると、以後は元JSONを手編集せずにCharacter Profileと生成条件を注入できます。

ComfyUI公式のAPI形式は、node IDをキーに `class_type` と `inputs` を持つ実行グラフです。Workflow Templatesでは元ファイルを保存し、実行時だけdeep copyへ値を注入します。

GUI:

```bash
local-ai gui
```

1. **Workflow Templates** タブを開く
2. `File -> Export Workflow (API)` で出力したJSONのpathを指定
3. **Analyze / Auto Detect**
4. positive / negative / seed / LoRA bindingを確認
5. **Save Template**
6. **Image Generation** タブでTemplateとCharacterを選択
7. Generate または Best-of-N

標準的なKSampler/CLIPTextEncode/LoraLoader構成は自動検出します。Custom Nodeを使うWorkflowではnode IDとinput nameをGUIから調整できます。

### Character Profileから自動注入される値

- generation prompt
- negative prompt
- LoRA filename
- LoRA model strength
- LoRA CLIP strength

GUIで入力した追加promptはCharacter Profileのpromptへ結合されます。

### Seed strategy

- `random`: 候補ごとに別seed
- `increment`: base seed + candidate index
- `fixed`: 全候補で同一seed

Best-of-Nでは `random` を推奨します。

CLIでテンプレートを確認することもできます。

```bash
local-ai workflow-template-list
local-ai workflow-template-inspect workflows/my_api.json
local-ai workflow-template-render my_template \
  --positive "ancient greek archer" \
  --negative "low quality" \
  --seed 12345 \
  --output /tmp/rendered_workflow.json
```

### Phase 6

- [x] Workflow Template store
- [x] KSampler positive/negative/seed auto-detection
- [x] LoraLoader auto-detection
- [x] GUI binding editor
- [x] Character Profile LoRA settings
- [x] prompt / negative prompt injection
- [x] random / fixed / increment seed strategy
- [x] LoRA injection
- [x] templated single generation
- [x] templated Best-of-N generation
- [x] original API workflow preserved


## Object-info driven Workflow Binding UI

Workflow Templatesのbinding設定は、ComfyUIの `GET /object_info` を利用してDropdown化されています。

ComfyUIが返すnode metadataには、nodeの表示名、カテゴリ、Python module、required/optional input、input typeなどが含まれます。Custom NodeもComfyUIサーバーへ登録されていれば候補に現れます。

GUIの **Workflow Templates** タブで:

1. API Workflow JSONを指定
2. **Analyze / Auto Detect**
3. Positive / Negative / Seed / LoRAそれぞれの **Node** をDropdownから選択
4. Nodeを選ぶと、そのnodeに実際に存在する **Input** だけが次のDropdownへ表示
5. 保存

Node表示例:

```text
6 · CLIP Text Encode [CLIPTextEncode]
3 · KSampler [KSampler]
15 · Power Lora Loader [PowerLoraLoader]
```

Input表示例:

```text
text · STRING
seed · INT
strength_model · FLOAT
lora_name · COMBO
```

ComfyUIが停止中でも、Workflow JSONに含まれるnode/inputからfallback候補を生成します。その場合は型表示が `UNKNOWN` になることがあります。

### Phase 7

- [x] ComfyUI `/object_info` adapter
- [x] live node metadata integration
- [x] Custom Node display/category/module metadata
- [x] Node Dropdown
- [x] node-dependent Input Dropdown
- [x] required/optional input type labels
- [x] offline fallback from Workflow JSON
- [x] existing Workflow Template binding format compatibility


## Live ComfyUI COMBO dropdowns

ComfyUIの `/object_info` が返すCOMBO候補を利用し、GUIで実在する値から選べるようになっています。

対象:

- Character ProfileのLoRA
- Checkpoint override
- Sampler override
- Scheduler override

ComfyUIのCOMBO inputは、従来形式の候補配列と、`COMBO + options` 形式の両方に対応しています。

### Character LoRA

CharactersタブのLoRAは、ComfyUIに現在登録されている `lora_name` COMBO候補を統合してDropdown表示します。

既存profileに候補外の値が保存されている場合に備え、custom valueも保持できます。

### Workflow Template bindings

Workflow TemplatesではPhase 7のNode/Input Dropdownに加え、以下もbindingできます。

- Checkpoint
- Sampler
- Scheduler

標準的なWorkflowでは:

- `CheckpointLoader*` の `ckpt_name`
- `KSampler*` の `sampler_name`
- `KSampler*` の `scheduler`

を自動検出します。

### Image Generation overrides

Image GenerationでWorkflow Templateを選ぶと、そのTemplateでbindingされたinputのCOMBO候補をライブ取得して以下を更新します。

```text
Checkpoint override ▼
Sampler override    ▼
Scheduler override  ▼
```

未指定ならWorkflowに保存されている値を維持します。

これにより、モデルやsampler/schedulerを切り替えるためにComfyUI Workflow JSONを編集する必要はありません。

### Phase 8

- [x] legacy COMBO option extraction
- [x] explicit COMBO/options extraction
- [x] global LoRA catalog
- [x] Character LoRA live dropdown
- [x] checkpoint binding
- [x] sampler binding
- [x] scheduler binding
- [x] checkpoint/sampler/scheduler auto-detection
- [x] template-specific COMBO choices
- [x] Image Generation override dropdowns
- [x] runtime checkpoint/sampler/scheduler injection


## Generation Presets

Image Generationタブで、Character・Workflow・Checkpoint・Sampler・Scheduler・解像度・Best-of-N・評価条件をPresetとして保存できます。

用途例:

- キャラクター通常立ち絵
- 戦闘顔グラ
- 歩行スプライト
- NPC立ち絵
- 背景素材

Presetに保存される主な項目:

- Character Profile
- Workflow Template
- Checkpoint
- Sampler
- Scheduler
- Width / Height
- Additional positive / negative prompt
- Seed strategy / seed
- Candidate count
- Top-k
- Required tags
- Semantic / Tag / Preference / Identity weights

GUIではImage Generation上部の **Generation Preset** から選択すると、これらが一括で復元されます。復元後に個別値を変更してもPresetは自動上書きされません。

### Save as new / Update selected

- **Save as new**: 現在の生成条件から新しいPresetを作成
- **Update selected**: 選択中Presetを現在値で更新

CharacterのLoRAはPresetに複製せず、Character Profile側を正本として参照します。LoRAを差し替えた場合、同じCharacterを使うPresetは次回生成から新しいLoRA設定を利用します。

### Resolution injection

標準的な `EmptyLatentImage` など、`width` / `height` inputを持つlatent nodeをWorkflow Template解析時に自動検出します。

ComfyUIのAPI-format Workflowでは、たとえば次のように解像度がnode inputとして保存されます。

```json
{
  "5": {
    "class_type": "EmptyLatentImage",
    "inputs": {
      "width": 832,
      "height": 1216,
      "batch_size": 1
    }
  }
}
```

PresetのWidth / Heightは実行時Workflowへ注入されます。

### Preset-specific ranking

用途ごとにBest-of-Nの評価比率も保存できます。

例: 顔グラ

```text
Semantic   0.30
Tags       0.15
Preference 0.15
Identity   0.40
```

例: 衣装資料

```text
Semantic   0.45
Tags       0.35
Preference 0.10
Identity   0.10
```

無効な評価軸はCompositeRankingService内で除外され、残りのweightが再正規化されます。

### Phase 9

- [x] GenerationPreset store
- [x] Preset create/update/load
- [x] Character / Workflow reference
- [x] checkpoint / sampler / scheduler persistence
- [x] width / height workflow bindings
- [x] resolution runtime injection
- [x] candidate count / top-k persistence
- [x] required-tag persistence
- [x] four ranking-weight persistence
- [x] preset-specific Best-of-N ranking
- [x] Character LoRA remains profile-owned


## Generation Queue

Generation Presetは `category / purpose / tags` で整理できます。

例:

```text
Preset: Character normal portrait
category: portrait
purpose: normal
tags: character, asset-set

Preset: Character battle face
category: face
purpose: battle
tags: character, asset-set

Preset: Character walk sprite
category: sprite
purpose: walk
tags: character, asset-set
```

統合GUIの **Generation Queue** タブではcategory / purpose / tagsでPresetを絞り込み、複数選択してQueueへ追加できます。

```text
Presets
  1. normal portrait
  2. battle face
  3. walk sprite
     ↓
Generation Queue
     ↓
1 -> 2 -> 3
```

Queueは `data/generation_queue.sqlite3` に永続化されます。

各itemは:

- queued
- running
- succeeded
- failed
- cancelled

の状態を持ちます。

実行時はPresetごとに現在のCharacter ProfileとWorkflow Templateを読み直し、Preset固有のcheckpoint / sampler / scheduler / resolution / Best-of-N / ranking weightsで生成します。

1件失敗した場合は既定では次Presetへ進みます。GUIの **Stop queue on first error** を有効にすると最初の失敗で停止します。

ComfyUI自体も `POST /prompt` でworkflowを実行queueへ追加しますが、本プロジェクトのGeneration Queueはその一段上で **Preset単位の作業順序**を管理します。

## Design documentation structure

詳細設計は単一の `docs/01_detailed_design.md` へ追記し続ける方式を廃止しました。

現在は:

```text
docs/
├── 00_overall_design.md
├── 01_detailed_design.md        # index only
├── design/
│   ├── 01_architecture.md
│   ├── 02_collection_rag.md
│   ├── 03_dataset_training.md
│   ├── 04_character_evaluation.md
│   ├── 05_comfyui_workflows.md
│   ├── 06_gui_presets.md
│   ├── 07_generation_queue.md
│   └── 08_config_cli_testing.md
└── adr/
```

今後の実装では、変更した責務に対応する設計MDだけを更新します。
システム境界が変わる場合のみ `00_overall_design.md` も更新し、大きな技術判断はADRへ記録します。


## Preset Bundle / Asset Set

複数Generation Presetの順序を、再利用可能なAsset Setとして保存できます。

例:

```text
Character full asset set
  1. normal portrait
  2. battle face
  3. walk sprite
```

保存先:

```text
data/preset_bundles/<bundle_id>.json
```

BundleはPreset内容を複製せず、順序付き `preset_ids` だけを保持します。

そのため:

- Presetのpromptを修正
- Checkpointを変更
- 解像度を変更
- Best-of-N評価weightを変更

してもAsset Setを更新する必要はありません。

### Asset Sets GUI

統合GUIの **Asset Sets** タブでは:

1. Presetを1つずつ追加
2. 一覧から選択
3. **Move Up / Move Down** で順序変更
4. Name / Description / Category / Tagsを設定
5. Save as new / Update selected
6. **Add Asset Set to Queue**

と操作できます。

**Add Asset Set to Queue** を押すと、保存済みPreset順のまま1つのbatchとしてGeneration Queueへ展開されます。

```text
Asset Set
  ├─ Preset A
  ├─ Preset B
  └─ Preset C
       ↓
Generation Queue
  A -> B -> C
```

Bundle内に削除済みPresetが含まれる場合は、残りだけを無言で実行せずmissing presetとしてエラーにします。

### Design ownership

Asset Setの現在仕様:

```text
docs/design/09_asset_sets.md
```

Queueへの展開:

```text
docs/design/07_generation_queue.md
```

GUI連携:

```text
docs/design/06_gui_presets.md
```
