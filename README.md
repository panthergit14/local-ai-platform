# local-ai-platform

ローカル環境で **収集・整理・学習管理 / 文章生成 / 画像生成** を分離して扱うための基盤です。

設計は先に文書化してあります。

- [全体設計](docs/00_overall_design.md)
- [詳細設計](docs/01_detailed_design.md)

## Phase 1 architecture

```text
CLI
 |
 +-- Collector -> Openverse
 +-- Writer    -> Ollama
 +-- Image     -> ComfyUI
 +-- Trainer   -> sd-scripts
```

## Setup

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

## Commands

状態確認:

```bash
local-ai doctor
```

文章生成:

```bash
local-ai write "古代ギリシャ風RPGの港町イベント案を3つ"
```

画像候補収集:

```bash
local-ai collect "ancient greek exomis" --limit 30
```

重複排除:

```bash
local-ai dedup datasets/raw/ancient_greek_exomis
```

ComfyUI Workflow送信:

```bash
local-ai image workflows/example_api.json
```

LoRA学習起動:

```bash
local-ai train training/configs/example.toml --base-model /path/to/model.safetensors
```

## Dataset policy

```text
raw -> review -> gold
   \-> rejected
```

自動収集した画像は直接goldに入れません。

## Local-only artifacts

以下はGit管理しません。

- model weights
- LoRA outputs
- collected image datasets
- generated images
- secrets
- local config

## Next

Phase 2:

- CLIP semantic filtering
- WD Tagger
- VLM captions
- RAG
- dataset review command/UI
