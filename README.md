# local-ai-platform

ローカル環境で **データ収集 → 整理 → 文章生成 → 画像生成 → 自動評価 → 人間レビュー → LoRA学習** を一貫して扱うための生成AI基盤です。

日常操作は統合GUIを中心にし、CLIは自動化・検証・デバッグ用途として残しています。

## What this project does

主な機能:

- **Image / Text Collection**
  - Openverse画像収集
  - Web本文収集
  - provenance / license metadata保存
  - pHash重複排除
  - OpenCLIP意味フィルタ
  - WD Tagger
  - Transformers captioning
- **Writer AI / RAG**
  - Ollama経由のローカルLLM
  - Ollama Embeddings
  - SQLite vector store
  - Character Profile文脈
- **Image AI / ComfyUI**
  - API-format Workflow実行
  - Workflow Template
  - /object_info によるnode/input/COMBO候補取得
  - prompt / negative prompt / seed / LoRA注入
  - checkpoint / sampler / scheduler / resolution override
- **Evaluation**
  - OpenCLIP prompt relevance
  - WD Tag required-tag score
  - Human Preference Score
  - Character Identity Score
  - Best-of-N ranking
- **Dataset Review / Training**
  - raw / review / gold / rejected
  - 人間Approve/Reject
  - sd-scripts LoRA training
  - SQLite Training Run Registry
- **Reusable generation**
  - Character Profile
  - Workflow Template
  - Generation Preset
  - Preset Bundle / Asset Set
  - Generation Queue

## Core architecture

~~~text
GUI / CLI
   ↓
Application Services
   ↓
Domain Ports / Models
   ↓
Adapters / Infrastructure
   ↓
Ollama / ComfyUI / Openverse / sd-scripts / SQLite / Filesystem
~~~

生成系の主要概念:

~~~text
Character Profile
  = identity / prompts / LoRA / reference images

Workflow Template
  = ComfyUI API workflow + semantic input bindings

Generation Preset
  = one reusable generation configuration

Preset Bundle / Asset Set
  = ordered reusable list of presets

Generation Queue
  = ordered execution of presets
~~~

## Quick start

Python 3.11+ を前提とします。

macOS / Linux:

~~~bash
python -m venv .venv
source .venv/bin/activate

pip install -e .
pip install -r requirements-ui.txt
pip install -r requirements-ml.txt

cp config.example.yaml config.yaml
~~~

Windows PowerShell:

~~~powershell
if (-not (Test-Path -LiteralPath .\.venv\Scripts\python.exe)) {
    python -m venv .venv
}

.\.venv\Scripts\python.exe -m pip install -e . -r requirements-ui.txt -r requirements-ml.txt

if (-not (Test-Path -LiteralPath config.yaml)) {
    Copy-Item -LiteralPath config.example.yaml -Destination config.yaml
}

.\.venv\Scripts\local-ai.exe --help
~~~

Ollama側では文章生成モデルとembeddingモデルを用意します。

~~~bash
ollama pull qwen3:8b
ollama pull qwen3-embedding:0.6b
~~~

既定接続先:

~~~text
Ollama:  http://127.0.0.1:11434
ComfyUI: http://127.0.0.1:8188
GUI:     http://127.0.0.1:7860
~~~

接続確認:

~~~bash
local-ai doctor
~~~

統合GUI起動:

~~~bash
local-ai gui
~~~

## Integrated GUI

現在の主要タブ:

- **Dashboard** — Ollama / ComfyUI / sd-scripts状態、Character / Review / Gold / Run / Feedback概要
- **Characters** — Character Profile、reference images、LoRA、generation / negative prompt
- **Workflow Templates** — API Workflow登録、node/input自動検出、/object_info metadata、各種binding
- **Writer** — Character-aware文章生成、optional RAG
- **Image Generation** — 3ペインWorkspace（設定 / 候補Gallery / 評価・Review）、Preset、single generation、Best-of-N
- **Asset Sets** — 複数Presetの順序付きBundle、並べ替え、Queue追加
- **Generation Queue** — 複数Preset / Asset Setの逐次実行
- **Image Collection** — Openverse収集、dedup、semantic filter、tag
- **Text Collection** — URL本文抽出、Markdown保存、optional RAG re-index
- **Dataset / Review** — Gallery、caption/tags編集、Approve / Reject
- **Training** — sd-scripts training、Run history

Generation Queueの実行イベントはローカルGPU競合を避けるため同時実行数1を基本としています。

## Image Generation Workspace

Image Generationは生成作業向けの3ペイン構成です。

~~~text
┌──────────────┬──────────────────────────┬──────────────────┐
│ Settings     │ Generated Candidates     │ Evaluation       │
│ ~30%         │ ~50%                     │ ~20%             │
├──────────────┼──────────────────────────┼──────────────────┤
│ Preset       │ large Best-of-N Gallery  │ selected preview │
│ Character    │ rank / total score       │ score table      │
│ Workflow     │ all candidates           │ detected tags    │
│ Model        │                          │ caption          │
│ Resolution   │                          │ Approve / Reject │
│ Prompt       │                          │                  │
└──────────────┴──────────────────────────┴──────────────────┘
~~~

Best-of-N後は全候補をrank順に中央Galleryへ表示します。top-k候補には `[REVIEW]` が付きます。

候補を選択すると右ペインへ以下を表示します。

- Total
- Semantic
- Tags
- Preference
- Identity
- detected tags
- Review caption

top-k候補はImage Generation画面から直接 **Approve -> gold / Reject** できます。top-k外候補は比較用のview-onlyです。

狭い画面ではGradioのRow/Column wrapにより縦方向へフォールバックします。

## Character Profiles

任意のキャラクターを登録できます。

保存内容:

- name
- description / setting
- generation prompt
- negative prompt
- notes
- LoRA filename
- LoRA model strength
- LoRA CLIP strength
- multiple reference images

保存先:

~~~text
data/characters/<character_id>/
├── profile.json
└── references/
~~~

特定キャラクター名をコードへ埋め込まない設計です。

### Character Identity Score

reference画像群をOpenCLIP image embeddingへ変換し、normalized centroidを作ります。

生成候補とのcosine similarityを **Character Identity Score** としてBest-of-Nランキングへ加えます。

これは顔認証ではなく、登録した基準画像全体との相対的な視覚類似度です。

## ComfyUI Workflow Templates

ComfyUIで作ったAPI-format Workflowを一度登録すると、以後は元JSONを毎回手編集する必要がありません。

ComfyUIではAPI実行用Workflowを File → Export Workflow (API) から出力できます。API-formatは数値node IDをキーに、各nodeの class_type と inputs を保持します。

基本手順:

1. ComfyUIでWorkflowを作成
2. API-format JSONをExport
3. GUIの **Workflow Templates** でJSON pathを指定
4. **Analyze / Auto Detect**
5. bindingを確認
6. **Save Template**

標準的なWorkflowでは以下を自動検出します。

- KSampler
  - seed
  - sampler_name
  - scheduler
  - positive / negative参照
- CLIPTextEncode
  - text
- LoraLoader
  - lora_name
  - strength_model
  - strength_clip
- CheckpointLoader*
  - ckpt_name
- width / heightを持つlatent node
  - width
  - height

元Workflowは変更せず、実行直前のdeep copyへ値を注入します。

### /object_info integration

ComfyUIの GET /object_info からnode表示名、category、Python module、required / optional inputs、input type、COMBO optionsを取得します。

Workflow Templateのbindingは:

~~~text
Node ▼
  ↓
Input ▼
~~~

として選択できます。

Custom NodeもComfyUIへ登録されていれば候補に現れます。ComfyUI停止中はWorkflow JSON由来のnode/inputへfallbackします。

### Live COMBO values

ComfyUIに実在する候補からGUI選択できます。

- Character LoRA
- Checkpoint
- Sampler
- Scheduler

COMBO metadataはlegacy形式と COMBO + options 形式の双方を正規化します。

## Generation Presets

Generation Presetは、1つの用途に必要な生成条件をまとめたものです。

用途例:

- 通常立ち絵
- 戦闘顔グラ
- 歩行スプライト
- NPC立ち絵
- 背景素材

保存項目:

- name
- category
- purpose
- tags
- Character Profile
- Workflow Template
- checkpoint
- sampler
- scheduler
- width / height
- additional positive / negative prompt
- seed strategy / seed
- candidate count
- top-k
- required tags
- semantic / tag / preference / identity weights

保存先:

~~~text
data/generation_presets/
~~~

CharacterのLoRAはPresetへ複製せず、Character Profileを正本とします。

## Best-of-N generation

複数候補を生成し、複合スコアで順位付けしてtop-kだけをReviewへ送ります。

~~~text
total =
  semantic_weight   * prompt relevance
+ tag_weight        * required-tag score
+ preference_weight * human preference
+ identity_weight   * character identity
~~~

利用不能な軸は無効化され、残りのweightを再正規化します。

重要なルール:

~~~text
automatic ranking -> review candidate
human approve      -> gold
gold               -> training data
~~~

自動評価のみでgoldへ昇格しません。

CLI例:

~~~bash
local-ai best-of-n \
  workflows/private/character_api.json \
  /path/to/ComfyUI/output \
  "ancient greek female archer" \
  --character my_character \
  --count 16 \
  --top-k 4 \
  --required-tag "blue hair"
~~~

## Preset Bundle / Asset Set

複数Presetの順序を再利用可能なAsset Setとして保存できます。

~~~text
Character full asset set
  1. normal portrait
  2. battle face
  3. walk sprite
~~~

保存先:

~~~text
data/preset_bundles/<bundle_id>.json
~~~

BundleはPreset内容をコピーせず、**順序付き preset IDs**だけを保持します。

そのためPreset側のprompt / model / resolution / evaluation設定を変更しても、Bundle更新は不要です。

Asset Setsタブでは:

1. Presetを追加
2. Move Up / Move Downで順序変更
3. Name / Description / Category / Tagsを設定
4. Save
5. **Add Asset Set to Queue**

削除済みPresetを参照しているBundleは、残存Presetだけを無言で実行せず明示エラーにします。

## Generation Queue

Generation Queueはアプリ側の **Preset単位の作業列**です。

~~~text
Asset Set / selected Presets
        ↓
Generation Queue
        ↓
Preset A
        ↓
Preset B
        ↓
Preset C
~~~

保存先:

~~~text
data/generation_queue.sqlite3
~~~

Queue item status:

- queued
- running
- succeeded
- failed
- cancelled

1件失敗した場合は既定では次へ進みます。GUIの **Stop queue on first error** を有効にすると最初の失敗で停止します。

ComfyUI自身も POST /prompt でWorkflowを実行キューへ追加します。本プロジェクトのGeneration Queueは、その一段上でPreset / Asset Set単位の作業順序を管理します。

## High-performance hardware profile

NVIDIA GPU + multi-core CPU + NVMe環境では、既定設定が高速化を自動利用します。

~~~text
OpenCLIP
  CUDA + batch=32 + TF32

WD Tagger
  ONNX CUDAExecutionProvider + batch=16
  CUDA unavailable -> CPU fallback

Captioner
  CUDA + batch=8 + BF16 autocast

sd-scripts
  BF16
  SDPA
  latent cache to disk
  persistent DataLoader workers
  max DataLoader workers = 4
~~~

`config.example.yaml` はlocal `config.yaml` のdefaultとしてdeep mergeされるため、
既存configに新規キーがなくても新しい性能設定を継承します。local側に同じキーを書けばoverrideできます。

### NVIDIA ONNX Runtime

WD TaggerをNVIDIA GPUで実行する場合はCPU版ONNX Runtimeの代わりにGPU版を使用します。

~~~powershell
.\.venv\Scripts\python.exe -m pip uninstall -y onnxruntime
.\.venv\Scripts\python.exe -m pip install -r requirements-nvidia.txt
~~~

確認:

~~~powershell
.\.venv\Scripts\local-ai.exe doctor
~~~

`ONNX EP` に `CUDAExecutionProvider`、`CUDA` に `AVAILABLE` が表示されればGPU経路が利用可能です。

ONNX Runtime CUDA EPは利用可能なCUDA/cuDNN DLLをpreloadしてからsessionを作成し、
失敗時はCPUExecutionProviderへfallbackします。

### Training performance notes

`--cache_latents --cache_latents_to_disk` はVAE計算を再利用して大規模datasetの反復学習を高速化します。
このcacheを使う場合、sd-scripts側の一部画像augmentationは利用できません。

`--cache_text_encoder_outputs` はさらに高速化できますが、Text Encoder LoRAを学習できなくなるため、
汎用defaultにはしていません。UNet/DiTのみを学習する用途では追加候補です。

## Dataset lifecycle

~~~text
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
  +-- manual reject
~~~

**自動処理だけでgoldへ昇格しません。**

主な保存先:

~~~text
datasets/
├── raw/
├── review/
├── gold/
├── rejected/
└── metadata/
~~~

metadata再同期:

~~~bash
local-ai metadata-sync
~~~

## Image collection

画像収集:

~~~bash
local-ai collect "ancient greek exomis" --limit 30
~~~

重複排除:

~~~bash
local-ai dedup datasets/raw/ancient_greek_exomis
~~~

意味フィルタ:

~~~bash
local-ai semantic-filter \
  datasets/raw/ancient_greek_exomis \
  "ancient greek one shoulder exomis clothing"
~~~

WD Tagger:

~~~bash
local-ai tag datasets/raw/ancient_greek_exomis
~~~

caption:

~~~bash
local-ai caption datasets/raw/ancient_greek_exomis --append
~~~

まとめて前処理:

~~~bash
local-ai prepare \
  datasets/raw/ancient_greek_exomis \
  "ancient greek one shoulder exomis clothing" \
  --caption
~~~

Reviewへ移動:

~~~bash
local-ai review datasets/raw/ancient_greek_exomis
~~~

## Web text collection / Local RAG

GUIのText CollectionではURLを1行ずつ入力し、本文をMarkdownとして保存できます。

~~~text
knowledge/collected/
~~~

各Markdownにはsource URLとcollected_atを残します。

RAG index:

~~~bash
local-ai rag-index knowledge/
~~~

質問:

~~~bash
local-ai rag-ask "キャラクター設定を要約して" --top-k 8
~~~

RAGはOllama Embeddings + SQLite vector storeです。

## Writer

CLI:

~~~bash
local-ai write "古代ギリシャ風RPGの港町イベント案を3つ"
~~~

GUIではCharacter Profileを指定して設定文脈を自動付与できます。

## Generated image evaluation

既存生成画像を評価:

~~~bash
local-ai evaluate-generated \
  outputs/comfyui/latest \
  "ancient greek female archer, blue hair"
~~~

Workflow送信後の新規画像を検知して評価:

~~~bash
local-ai generate-evaluate \
  workflows/private/example_api.json \
  /path/to/ComfyUI/output \
  "ancient greek female archer"
~~~

evaluation manifest:

~~~text
outputs/evaluations/*.jsonl
~~~

## Bulk Review Workspace

Dataset / Reviewは大量画像向けのバルク選別に対応しています。

~~~text
Review collection
  -> filename / caption filter
  -> paged Gallery (25 / 50 / 100 / 200)
  -> click thumbnails to toggle selection
  -> Select page / Invert page / Clear selection
  -> Approve selected -> gold / Reject selected
~~~

Galleryの選択状態はページ移動後も保持されます。collectionを変更するとselectionはclearされます。

単一画像のPreview、caption/tags編集、Approve / Rejectも引き続き利用できます。

## Review / Feedback

Review UI単体も起動できます。

~~~bash
local-ai review-ui
~~~

Approve / Reject履歴:

~~~text
data/feedback.sqlite3
~~~

統計:

~~~bash
local-ai feedback-stats
~~~

Preference ScoreはApprove/Reject画像のOpenCLIP embeddingを利用します。

## Curated Danbooru export

`aipracticecafe/curated-danbooru-2026` のParquet shardを、sd-scripts向けのWebP + TXTへ展開できます。

既定値は i7-14700 / NVMe クラスを想定した速度優先設定です。

~~~powershell
.\.venv\Scripts\python.exe tools\export_curated_danbooru.py
~~~

既定設定:

~~~text
source      datasets/hf/curated-danbooru-2026
output      datasets/training/curated_danbooru_2026
workers     12
batch size  256
WebP        quality=95, method=0
~~~

既存の `<booru_id>.webp` と `<booru_id>.txt` が両方存在するrowはskipするため、途中終了後も同じコマンドで再開できます。

CPU/SSD状況に応じて調整できます。

~~~powershell
.\.venv\Scripts\python.exe tools\export_curated_danbooru.py --workers 16 --batch-size 256
~~~

進捗にはtotal rows、new / skipped / failed、images/sec、elapsed、ETAを表示します。

Exporterは既存WebPをPillow `Image.verify()` で検証し、破損ファイルは元Parquetから自動再生成します。
画像とcaptionは一時ファイルへ書いてからrenameするため、途中停止によるpartial outputを残しにくい構成です。

### Validate exported training images

学習開始前に全WebPを並列検証できます。

~~~powershell
.\.venv\Scripts\python.exe tools\validate_training_images.py
~~~

破損画像と対応captionを隔離する場合:

~~~powershell
.\.venv\Scripts\python.exe tools\validate_training_images.py --quarantine
~~~

既知の破損画像だけ再生成する場合は、そのWebPだけ削除してExporterを再実行します。

~~~powershell
Remove-Item datasets\training\curated_danbooru_2026\2586684.webp
.\.venv\Scripts\python.exe tools\export_curated_danbooru.py
~~~

`datasets/hf/` と `datasets/training/` は再取得・再生成可能な大容量データのためGit管理しません。

## Curated Danbooru 2026 domain LoRA

現在の338,010枚前後のexport済み画像を使う初期profileです。

Dataset config:

~~~text
training/configs/curated_danbooru_2026.toml
~~~

既定条件:

~~~text
resolution            1024
batch_size            1
bucket                enabled
bucket_no_upscale     true
min/max bucket        512 / 1536
repeats               1
network_dim           64
network_alpha         32
optimizer             AdamW8bit
learning_rate         1e-4
unet_lr               1e-4
text_encoder_lr       5e-6 5e-6
scheduler             cosine
warmup                500 steps
epochs                1
mixed precision       bf16
gradient checkpoint   enabled
attention             SDPA
latent cache          disk
~~~

実行:

このprofileは **SDXL系ベースモデル** を対象にし、`sdxl_train_network.py` を使用します。

~~~powershell
.\.venv\Scripts\local-ai.exe train training\configs\curated_danbooru_2026.toml --base-model "C:\path\to\sdxl_base_or_anime_checkpoint.safetensors" --name anime_domain_v1 --profile anime_domain_4060ti_16gb
~~~

GUIでは **Training** タブの `Training profile` から
`anime_domain_4060ti_16gb` を選択します。

Current sd-scripts builds expose the SDXL text encoder LoRA learning rate as
`--text_encoder_lr` with multiple values, so this profile passes
`--text_encoder_lr 5e-6 5e-6`.

GPU使用状況は別PowerShellで確認できます。

~~~powershell
nvidia-smi -l 1
~~~

追加datasetを後から混ぜる場合は、既存フォルダへコピーして混ぜるのではなくTOMLへsubsetを追加します。

~~~toml
  [[datasets.subsets]]
  image_dir = "datasets/training/curated_danbooru_2026"
  num_repeats = 1

  [[datasets.subsets]]
  image_dir = "datasets/training/another_dataset"
  num_repeats = 1
~~~

比率を強めたいdatasetだけ `num_repeats` を増やします。

Training Profileは共通のGPU/CPU高速化設定と用途別ハイパーパラメータを分離します。
`standard_lora` はSD1.x/2.x向け `train_network.py`、
`anime_domain_4060ti_16gb` はSDXL向け `sdxl_train_network.py` を使います。

## LoRA training

sd-scripts を external/sd-scripts に配置するか、config.yaml のpathを変更します。

~~~bash
local-ai train \
  training/configs/example.toml \
  --base-model /path/to/model.safetensors \
  --name character_lora
~~~

Training Run Registry:

~~~bash
local-ai runs
local-ai run-show <run_id>
~~~

保存先:

~~~text
data/runs.sqlite3
~~~

## Workflow Template CLI

Template一覧:

~~~bash
local-ai workflow-template-list
~~~

API Workflow解析:

~~~bash
local-ai workflow-template-inspect workflows/my_api.json
~~~

render確認:

~~~bash
local-ai workflow-template-render my_template \
  --positive "ancient greek archer" \
  --negative "low quality" \
  --seed 12345 \
  --output /tmp/rendered_workflow.json
~~~

## Configuration

主設定:

~~~text
config.yaml
~~~

雛形:

~~~text
config.example.yaml
~~~

主な設定:

- dataset / metadata paths
- Character / Workflow / Preset / Asset Set paths
- Generation Queue DB
- Openverse
- OpenCLIP
- WD Tagger
- caption model
- Ollama writer / embedding model
- RAG
- ComfyUI URL
- Best-of-N defaults
- Review UI
- sd-scripts

## Local state

~~~text
data/
├── characters/
├── workflow_templates/
├── generation_presets/
├── preset_bundles/
├── generation_queue.sqlite3
├── feedback.sqlite3
├── runs.sqlite3
└── rag.sqlite3
~~~

## Git policy

以下は原則Gitへコミットしません。

- model weights
- checkpoints
- LoRA outputs
- collected datasets
- generated images
- private knowledge files
- SQLite runtime databases
- evaluation manifests
- secrets
- local config.yaml

## Design documentation

設計文書は現在の実装に合わせて責務別に分割しています。

~~~text
docs/
├── 00_overall_design.md
├── 01_detailed_design.md
├── design/
│   ├── 01_architecture.md
│   ├── 02_collection_rag.md
│   ├── 03_dataset_training.md
│   ├── 04_character_evaluation.md
│   ├── 05_comfyui_workflows.md
│   ├── 06_gui_presets.md
│   ├── 07_generation_queue.md
│   ├── 08_config_cli_testing.md
│   └── 09_asset_sets.md
└── adr/
~~~

入口:

- [全体設計](docs/00_overall_design.md)
- [詳細設計 Index](docs/01_detailed_design.md)
- [Documentation Index](docs/README.md)
- [ADR Index](docs/adr/README.md)

更新ルール:

- システム境界変更 → docs/00_overall_design.md
- 機能仕様変更 → 対応する docs/design/*.md
- 大きな技術判断 → docs/adr/*.md
- 利用方法変更 → README.md
- docs構造変更 → docs/README.md

## Main CLI commands

~~~text
local-ai gui
local-ai doctor
local-ai write
local-ai collect
local-ai dedup
local-ai semantic-filter
local-ai tag
local-ai caption
local-ai prepare
local-ai review
local-ai metadata-sync
local-ai review-ui
local-ai rag-index
local-ai rag-ask
local-ai image
local-ai evaluate-generated
local-ai generate-evaluate
local-ai best-of-n
local-ai feedback-stats
local-ai workflow-template-list
local-ai workflow-template-inspect
local-ai workflow-template-render
local-ai train
local-ai runs
local-ai run-show
~~~

## Current state

現在実装済みの主要機能:

- collection / metadata / dedup / semantic filter
- WD Tagger / caption
- local RAG
- human review / gold lifecycle
- training run registry
- generated-image evaluation
- Best-of-N
- human preference feedback
- generic Character Profiles
- Character Identity Score
- integrated GUI
- ComfyUI Workflow Templates
- /object_info binding UI
- live LoRA / checkpoint / sampler / scheduler catalogs
- Generation Presets
- preset-specific resolution / evaluation policy
- categorized presets
- persistent Generation Queue
- Preset Bundle / Asset Set
- Asset Set -> Queue expansion

## Notes

- ComfyUI Workflow Templateには **API-format Workflow** を使用してください。
- QueueはローカルGPU競合を避けるため逐次実行を基本としています。
- 自動評価は人間レビューを置き換えません。
- Character Identity Scoreは本人認証ではなく生成候補の相対ランキング用途です。
