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

### Next

- metadata status synchronization
- interactive/manual review UI
- RAG source citation formatting
- incremental index hashing
- training-run registry
- generated-image evaluation loop
