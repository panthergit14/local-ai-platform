# 01. 詳細設計

## 1. スコープ

Phase 1で実装する最小機能を定義する。

- CLI
- 設定ロード
- Writer API
- Openverse画像検索
- 画像ダウンロード
- provenance metadata保存
- 画像サイズ検査
- pHash重複排除
- ComfyUI workflow submit
- sd-scripts training process launch

CLIP、WD Tagger、VLM、RAGはInterfaceと拡張点のみ用意し、Phase 2で追加する。

## 2. Python package構成

```text
src/local_ai/
├── application/
│   ├── collect_service.py
│   ├── writer_service.py
│   ├── image_service.py
│   └── training_service.py
├── domain/
│   ├── models.py
│   ├── ports.py
│   └── errors.py
├── adapters/
│   ├── openverse.py
│   ├── ollama.py
│   ├── comfyui.py
│   └── sd_scripts.py
└── infrastructure/
    ├── config.py
    ├── logging.py
    ├── filesystem.py
    └── image_utils.py
```

## 3. Domain model

### ImageCandidate

```text
id
query
image_url
landing_page_url
title
creator
source
license
license_version
license_url
reported_width
reported_height
local_path
actual_width
actual_height
status
rejection_reason
```

### CollectionStatus

- raw
- review
- gold
- rejected
- failed

### TrainingRequest

```text
dataset_config
base_model
output_dir
output_name
trainer
extra_args
```

## 4. Ports

外部依存をInterface化する。

### ImageSourcePort

```python
class ImageSourcePort(Protocol):
    def search(self, query: str, limit: int) -> list[ImageCandidate]:
        ...
```

### WriterPort

```python
class WriterPort(Protocol):
    def generate(self, prompt: str, system: str | None = None) -> str:
        ...
```

### ImageGeneratorPort

```python
class ImageGeneratorPort(Protocol):
    def submit(self, workflow: dict) -> dict:
        ...
```

### TrainerPort

```python
class TrainerPort(Protocol):
    def run(self, request: TrainingRequest) -> int:
        ...
```

## 5. Collector処理フロー

```text
CLI
 |
 v
CollectService
 |
 +-- ImageSourcePort.search()
 |
 +-- download()
 |
 +-- verify image decode
 |
 +-- minimum resolution check
 |
 +-- write local file
 |
 +-- append metadata.jsonl
 |
 v
datasets/raw/<slug>/
```

Phase 1では自動検査を通った画像も `raw` に置く。

`review` への昇格は将来の `review` コマンドで明示的に行う。

### metadata JSONL

1画像1行。

例:

```json
{
  "schema_version": 1,
  "id": "...",
  "query": "ancient greek exomis",
  "image_url": "...",
  "landing_page_url": "...",
  "creator": "...",
  "license": "by",
  "license_url": "...",
  "local_path": "datasets/raw/...",
  "status": "raw",
  "actual_width": 1024,
  "actual_height": 1536
}
```

## 6. 重複排除

Phase 1ではpHashを利用。

### 判定

```text
distance <= configured threshold
=> duplicate
```

重複画像は削除せず `datasets/rejected/duplicates/` へ移動する。

理由:
- 誤判定時に復元できる
- 処理監査が可能
- threshold変更後の再評価が可能

## 7. Writer

### Ollama Adapter

使用Endpoint:

```text
POST /api/chat
GET  /api/tags
```

Application層はOllama固有JSONを知らない。

### WriterService

Phase 1では単純なPrompt passthrough。

Phase 2でRAG Context injectionを追加予定。

## 8. Image Generator

### ComfyUI Adapter

API形式のWorkflow JSONを受け取り、ComfyUIへ送信する。

WorkflowはGit管理可能なJSONとして `workflows/` に置く。

モデルパスや個人固有のファイル名を含むWorkflowは `workflows/private/` に置きGit除外する。

## 9. Training

### sd-scripts Adapter

公式のLoRA学習では `train_network.py` と `--dataset_config` を利用できる。

初期実装ではsubprocessとして起動する。

Application層は以下だけを指定する。

- dataset config
- pretrained model
- output dir
- output name
- mixed precision

モデル系列ごとの特殊な学習スクリプトはPhase 2以降でStrategy化する。

### 注意

sd-scriptsはSDXL、SD3/3.5、FLUX.1等で専用スクリプトや設定が異なるため、単一の固定コマンドへ過剰に一般化しない。

## 10. Config

`config.example.yaml`:

```yaml
project:
  name: local-ai-platform

paths:
  datasets: datasets
  metadata: datasets/metadata
  sd_scripts: external/sd-scripts
  training_outputs: outputs/training

collector:
  provider: openverse
  max_images: 100
  min_width: 768
  min_height: 768
  timeout_seconds: 30
  dedup:
    phash_distance: 5

writer:
  provider: ollama
  base_url: http://127.0.0.1:11434
  model: qwen3:8b

image:
  provider: comfyui
  base_url: http://127.0.0.1:8188

training:
  provider: sd-scripts
  python: python
  mixed_precision: bf16
```

ローカルの `config.yaml` はGit除外する。

## 11. CLI

```text
local-ai doctor
local-ai write "..."
local-ai collect "..." --limit 50
local-ai dedup datasets/raw/foo
local-ai image workflows/example.json
local-ai train training/configs/example.toml --base-model ...
```

初期実装では `python -m local_ai.cli` でも実行可能にする。

## 12. Error policy

### Recoverable

- 画像1件のdownload失敗
- decode失敗
- 小サイズ
- metadata欠損

=> その画像だけfailed/rejectedとして継続。

### Fatal

- config parse failure
- output directory作成不可
- Ollama接続不能時のwrite
- ComfyUI接続不能時のimage
- sd-scripts missing時のtrain

=> CLI exit code != 0。

## 13. Logging

標準 `logging` を使用。

Phase 1:
- console log
- INFO default
- DEBUG selectable

Phase 2:
- JSON log optional
- training run id
- collection run id

## 14. Test strategy

### Unit

- config loader
- slug generation
- image extension判定
- pHash duplicate判定
- Openverse response mapping

### Integration

Mock HTTP serverを使い:
- Ollama adapter
- Openverse adapter
- ComfyUI adapter

### External integration

実サービス依存テストは通常テストから分離する。

## 15. 編集・確認しやすさのルール

- 1ファイル300行を目安に超えたら分割検討
- public class/functionにはdocstring
- config key追加時はexampleとdocsを同時更新
- CLI変更時はREADMEも更新
- 外部サービス変更時はAdapter以外への影響を最小化
- 大きな設計判断はADR
- TODOをコード内に散らさずIssueまたはRoadmapへ集約

## 16. Phase 1 Acceptance Criteria

以下を満たせばPhase 1の骨格完成とする。

- `doctor` がOllama/ComfyUI/sd-scriptsの状態を表示する
- `write` がOllama経由で文章生成できる
- `collect` がOpenverse検索結果を保存しmetadataを残す
- 小さすぎる/壊れた画像を除外できる
- `dedup` が類似画像をrejectedへ移動する
- `image` がComfyUI API Workflowを送信できる
- `train` がsd-scripts学習を起動できる
- 大容量ファイル/秘密情報をGit管理しない
- 設計文書とコード構成が一致する
