# 00. 全体設計

## 1. 目的

本リポジトリは、ローカル環境で動作する生成AI基盤を、収集・文章生成・画像生成・学習・評価・人間レビューまで一貫して扱う。

現在の主要サブシステムは以下。

1. **Collector / Dataset Manager**
   - 画像収集
   - Web文章収集
   - provenance / license保存
   - 重複排除
   - semantic filter
   - tag / caption
   - raw / review / gold / rejected管理

2. **Writer AI / RAG**
   - Ollama経由のローカルLLM
   - Character Profile文脈
   - Markdown/TXTのRAG
   - Web収集資料のKnowledge化

3. **Image AI / ComfyUI**
   - ComfyUI API Workflow実行
   - Workflow Template
   - /object_infoによるnode/input/COMBO候補取得
   - Character Profileのprompt / LoRA注入
   - Checkpoint / sampler / scheduler / resolution override
   - Best-of-N生成

4. **Evaluation / Review**
   - OpenCLIP semantic score
   - WD Tag required-tag score
   - human preference score
   - Character Identity Score
   - top-k review
   - human Approve / Reject

5. **Training / Feedback**
   - gold dataset
   - sd-scripts LoRA training
   - Training Run Registry
   - human review feedback

6. **GUI / Preset / Queue**
   - Gradio統合GUI
   - Generation Preset
   - category / purpose / tags
   - Preset Bundle / Asset Set
   - Generation Queueによる複数Preset逐次実行

## 2. 基本方針

### 2.1 Layer分離

```text
GUI / CLI
   ↓
Application Services
   ↓
Domain Ports / Models
   ↓
Adapters / Infrastructure
   ↓
Ollama / ComfyUI / Openverse / sd-scripts / SQLite / Filesystem
```

UIやCLIへ外部API固有処理を書かない。

### 2.2 データ状態を明示する

```text
raw -> review -> gold
         └-----> rejected
```

自動処理だけでgoldへ昇格しない。

### 2.3 Character / Workflow / Presetを分離する

```text
Character Profile
  = identity / prompt / LoRA / references

Workflow Template
  = ComfyUI graph + semantic input bindings

Generation Preset
  = use-case specific combination and overrides

Preset Bundle / Asset Set
  = reusable ordered list of presets

Generation Queue
  = ordered execution of presets
```

同じCharacterを複数用途で再利用し、LoRA変更時にPresetを大量更新しない。

### 2.4 外部情報を追跡可能にする

収集データは可能な限りsource URL、creator、license、query、collected_atを保持する。

### 2.5 自動評価を教師データの正解にしない

```text
automatic score -> review candidate
human approve    -> gold
gold             -> training
```

自己生成物の誤りが自動再学習で固定化されることを避ける。

## 3. 現行システム構成

```text
local-ai-platform/
├── docs/
│   ├── 00_overall_design.md
│   ├── 01_detailed_design.md
│   ├── design/
│   └── adr/
├── src/local_ai/
│   ├── application/
│   ├── domain/
│   ├── adapters/
│   ├── infrastructure/
│   └── ui/
├── datasets/
├── knowledge/
├── training/
├── workflows/
├── data/
├── outputs/
└── tests/
```

## 4. 主要技術

- Writer: Ollama
- Image generation: ComfyUI
- Image collection: Openverse
- Semantic/image embedding: OpenCLIP
- Anime tagger: WD Tagger
- Caption: Transformers image-to-text
- Web text extraction: Trafilatura
- RAG store: SQLite
- Training: sd-scripts
- GUI: Gradio
- Local state: JSON / JSONL / SQLite

## 5. 主要生成フロー

```text
Character Profile
      +
Workflow Template
      +
Generation Preset
      ↓
runtime workflow rendering
      ↓
ComfyUI
      ↓
N candidates
      ↓
semantic + tags + preference + identity
      ↓
top-k
      ↓
Review
      ↓
Approve
      ↓
Gold
      ↓
LoRA training
```

複数Presetをまとめて扱う場合:

```text
Preset selection / Asset Set expansion
  ↓
Generation Queue
  ↓
Preset A -> Preset B -> Preset C
  ↓
各Presetごとに上記生成/評価フロー
```

ComfyUI側では `POST /prompt` がWorkflowをサーバー実行キューへ追加し、`/queue` と `/history/{prompt_id}` で実行状態を取得できる。アプリ側Generation Queueはこれとは別に「Preset単位の作業列」を管理する。 

## 6. 非機能要件

### 保守性

- 詳細設計は責務別に `docs/design/` へ分割
- 1テーマ1設計ファイル
- UI callbackに業務ロジックを集約しない
- 外部依存はAdapterへ隔離
- 大きな判断はADRへ記録

### 再現性

保存可能にする:

- Character
- Workflow Template
- Generation Preset
- model/checkpoint
- LoRA
- sampler/scheduler
- width/height
- prompts
- seed
- candidate count/top-k
- ranking weights

### 可観測性

- collection status
- training run
- generation queue item status
- evaluation manifest
- feedback stats

### 安全な失敗

- 1 item失敗で全データを壊さない
- Queue item失敗はstatus/errorを保存
- 自動処理でgoldへ昇格しない

## 7. 永続データ

Git管理しないものを含む主要ローカル状態:

```text
data/
├── characters/
├── workflow_templates/
├── generation_presets/
├── preset_bundles/
├── generation_queue.sqlite3
├── feedback.sqlite3
├── runs.sqlite3
└── rag.sqlite3
```

大量生成物・モデル・秘密情報はGitへコミットしない。

## 8. 現在の実装段階

### 実装済み

- Collector / metadata / dedup / semantic filter
- WD Tagger / caption
- RAG
- Review UI / gold lifecycle
- Training run registry
- Generated image evaluation
- Best-of-N
- Human preference feedback
- Character Profile / Identity Score
- Integrated GUI
- Workflow Template injection
- /object_info binding UI
- live COMBO catalogs
- Generation Preset
- preset-specific resolution/ranking

### 追加実装済み

- Generation Preset category / purpose / tags
- persistent Generation Queue
- 複数Preset逐次実行
- stop-on-error / continue-on-error
- Queue状態表示
- Preset Bundle / Asset Set
- Asset SetからGeneration Queueへの1操作展開

## 9. 設計文書管理

詳細設計は `docs/design/` を正本とする。

`docs/01_detailed_design.md` は索引のみとし、今後の詳細追記先にはしない。

更新規則:

- システム境界変更 -> 本書
- 機能仕様変更 -> 対応する `docs/design/*.md`
- 技術判断 -> ADR
- 利用方法 -> root README
- docs構造 -> `docs/README.md`
