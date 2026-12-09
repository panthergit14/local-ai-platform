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


---

# Phase 2 詳細設計: 自動選別・タグ・キャプション・Review

## 17. Phase 2 スコープ

この段階では以下を追加する。

- OpenCLIPによる画像とテキストの意味類似度評価
- WD Taggerによるアニメ系タグ生成
- Transformers image-to-textモデルによる自然文キャプション
- `raw -> review` 昇格コマンド
- caption/tag sidecar `.txt` の生成
- optional ML依存関係の分離

RAGは次の実装単位に分離する。画像データパイプラインと文章知識基盤を同一変更に混ぜない。

## 18. 新規Ports

### SemanticFilterPort

```python
class SemanticFilterPort(Protocol):
    def score(self, image_path: Path, text: str) -> float:
        ...
```

返り値は0.0〜1.0の比較用スコアとして扱う。異なるCLIPモデル間で同一閾値が完全互換であるとは仮定しない。

### TaggerPort

```python
class TaggerPort(Protocol):
    def tag(self, image_path: Path) -> list[str]:
        ...
```

### CaptionerPort

```python
class CaptionerPort(Protocol):
    def caption(self, image_path: Path) -> str:
        ...
```

## 19. Semantic Filter

初期AdapterはOpenCLIPとする。

処理:

```text
image
  -> preprocess
  -> encode_image(normalized)

query
  -> tokenizer
  -> encode_text(normalized)

score = cosine similarity mapped to 0..1
```

CLIPは「正しい/誤り」の絶対判定器として扱わない。検索語との関連度による候補順位付け・粗い除外に使う。

閾値未満の画像は削除せず `datasets/rejected/semantic/` へ移動する。

## 20. WD Tagger

初期モデル:

```text
SmilingWolf/wd-eva02-large-tagger-v3
```

モデルと閾値はconfigで差し替え可能とする。

公式モデルカードの推奨値を初期値の参考にするが、プロジェクトの目的に応じて調整できるようにする。

タグは以下を分離して扱える構造にする。

- rating
- character
- general

Phase 2 CLIでは学習キャプション向けにgeneral + characterを主に利用する。

## 21. VLM Caption

TransformersのAutoProcessor + AutoModelForImageTextToTextを利用するAdapterを用意する。

モデル名はconfig指定。

初期値は軽量な汎用image-to-textモデルを例示するが、モデル本体はGit管理しない。

## 22. Sidecar Caption

画像と同じstemの `.txt` を生成する。

例:

```text
00001.png
00001.txt
```

モード:

- `tags`: WD Tagger結果
- `caption`: VLM自然文
- `combined`: tag列 + 自然文

sd-scriptsのcaption file運用へそのまま接続できる形を維持する。

## 23. Review昇格

`review` コマンドは、指定フォルダ内の画像を `datasets/review/<collection>/` へ移動する。

重要:

- 自動処理だけで `gold` へ昇格しない
- sidecar `.txt` があれば画像と一緒に移動する
- provenance metadataは削除しない
- Phase 3でmetadata statusの一括更新を追加する

## 24. CLI追加

```text
local-ai semantic-filter <folder> "<text>" [--threshold N]
local-ai tag <folder>
local-ai caption <folder>
local-ai prepare <folder> "<text>"
local-ai review <folder>
```

### prepare

以下を順番に実行する便利コマンド。

```text
dedup
 -> semantic-filter
 -> tag
 -> optional caption
```

個別処理コマンドも残し、デバッグと再実行を容易にする。

## 25. ML依存関係

通常CLIとCIを重くしないため、ML依存を `requirements-ml.txt` へ分離する。

想定:

- torch
- torchvision
- open_clip_torch
- transformers
- huggingface_hub
- onnxruntime
- numpy
- pandas

Adapter内ではimportを遅延させる。ML依存が未導入でも `doctor`、Openverse収集、基本CLIは利用可能にする。

## 26. Phase 2 Acceptance Criteria

- CLIPスコアによって候補をrejectedへ分離できる
- WD Taggerで画像ごとのtxtタグを生成できる
- VLMで自然文captionを生成できる
- rawデータをreviewへ明示的に昇格できる
- ML機能未導入時に分かりやすいエラーを返す
- configでモデル/thresholdを変更できる
- Phase 1の軽量CIがMLモデルdownloadなしで成功する


## 27. RAG設計

文章生成側の知識参照は、初期実装では外部Vector DBを必須にしない。

構成:

```text
Markdown / TXT
   |
   v
DocumentLoader
   |
   v
Chunker
   |
   v
EmbeddingPort (Ollama /api/embed)
   |
   v
SQLiteVectorStore
   |
   +-- chunks
   +-- embeddings
   +-- source path
   +-- chunk index
   |
question
   |
   v
embedding
   |
   v
cosine similarity top-k
   |
   v
context injection
   |
   v
WriterPort
```

### 27.1 EmbeddingPort

```python
class EmbeddingPort(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]:
        ...
```

初期AdapterはOllamaの `POST /api/embed` を利用する。

### 27.2 VectorStorePort

```python
class VectorStorePort(Protocol):
    def replace_source(self, source: str, chunks: list[StoredChunk]) -> None:
        ...
    def search(self, query_embedding: list[float], limit: int) -> list[StoredChunk]:
        ...
```

初期実装はSQLite。

理由:
- ローカルのみで完結
- 追加サーバー不要
- 小〜中規模のゲーム設定資料に十分
- 後からChroma/Qdrant等のAdapterへ差し替え可能

### 27.3 Chunking

初期値:
- chunk_chars: 1800
- overlap_chars: 200

段落境界を優先しつつ、巨大段落は文字数で分割する。

### 27.4 対象ファイル

初期対応:
- `.md`
- `.txt`

バイナリ/PDF/DOCXは別Loaderとして後から追加する。

### 27.5 CLI

```text
local-ai rag-index knowledge/
local-ai rag-ask "ヴェーラの加入経緯は？" --top-k 5
```

### 27.6 RAG回答ルール

Writerへ渡すsystem/contextでは以下を明示する。

- retrieved contextを優先
- contextにない事実を勝手に確定しない
- source pathを保持し、将来的に引用表示できるようにする

## 28. Phase 2 完了条件

Phase 2は以下を満たした時点で完了とする。

- semantic filter
- WD Tagger
- VLM caption
- review昇格
- Ollama embeddings
- SQLite local RAG
- RAG index / ask CLI
- optional ML依存が通常CIを壊さない


---

# Phase 3 詳細設計: Metadata同期・Review UI・Training Run・生成評価

## 29. Metadataを状態の正本として扱う

Phase 1/2では収集時にJSONLへprovenanceを保存していたが、その後の
`raw -> review -> gold/rejected` の移動で `local_path/status` が古くなる可能性がある。

Phase 3では `MetadataStore` を導入し、ファイル移動を伴う処理は必ずmetadata更新を同一操作として行う。

### 更新対象

- local_path
- status
- rejection_reason
- reviewed_at
- review_decision
- semantic_score
- evaluation_score
- last_updated_at

### 方針

- 既存JSONL形式を維持する
- 1回の更新では対象manifestを一時ファイルへ書き、置換する
- 一致キーは原則 `local_path`、補助的に `id`
- 更新不能でも画像ファイルを勝手に削除しない
- 将来SQLite metadata backendへ置換できるようRepository化可能な責務に保つ

## 30. Review UI

初期UIはローカル専用Gradioアプリとする。

理由:
- 画像Galleryと選択イベントを標準で持つ
- Pythonのみで構築できる
- ローカル開発用途では十分
- UI層をApplication Serviceから分離できる

### 機能

- review配下のcollection選択
- 画像Gallery表示
- 画像選択
- 現在のsidecar caption表示・編集
- Approve -> goldへ移動
- Reject -> rejected/manualへ移動
- Skip
- Refresh

### 重要ルール

Review UIは人間判断のUIであり、自動評価結果は参考情報に留める。
Approve操作だけが `gold` へ昇格できる。

## 31. Training Run Registry

学習処理を単なるsubprocess実行ではなく、run単位で追跡する。

### TrainingRun

```text
run_id
status
created_at
started_at
finished_at
dataset_config
base_model
output_dir
output_name
trainer
command
exit_code
notes
```

### Status

- queued
- running
- succeeded
- failed
- cancelled

### Storage

初期実装はSQLite。

```text
data/runs.sqlite3
```

### CLI

```text
local-ai train ...
local-ai runs
local-ai run-show <run_id>
```

既存trainコマンドはregistryを経由してrunを作成し、
開始・終了・exit codeを記録する。

## 32. Generated Image Evaluation

生成物の自動評価は「絶対的な正解判定」ではなく、再生成・再学習候補を絞るための補助スコアとする。

初期評価器:

1. OpenCLIP prompt relevance
2. optional reference-image perceptual similarity
3. optional WD tags requirement

Phase 3の最小実装ではOpenCLIP prompt relevanceを必須評価として用いる。

### EvaluationRecord

```text
image_path
prompt
semantic_score
passed
threshold
evaluated_at
```

結果はJSONLで保存する。

```text
outputs/evaluations/<run-or-folder>.jsonl
```

### CLI

```text
local-ai evaluate-generated <folder> "<prompt>" [--threshold N]
```

pass/failに応じてファイルを自動移動するオプションは初期値OFFとする。
評価結果を失わず、人間が判断できる状態を優先する。

## 33. Generate -> Evaluate Loop

ComfyUIの生成処理と評価処理を連結するためのApplication Serviceを用意する。

初期ループ:

```text
ComfyUI workflow submit
  -> prompt_id
  -> poll history
  -> output image paths/metadata取得
  -> local output directoryを評価
  -> evaluation manifest作成
```

ComfyUIの出力ファイルがローカル共有ディレクトリにある前提で、
Phase 3では「workflow送信後に指定output folderを評価」する方式を採用する。

将来:
- WebSocket進捗
- prompt_id単位のoutput取得
- 自動再生成
- best-of-N
- training feedback
を追加する。

## 34. Phase 3 Acceptance Criteria

- raw/review/gold/rejected移動時にmetadata path/statusが同期する
- Review UIでapprove/rejectとcaption編集ができる
- trainがrun registryへ状態を記録する
- runs/run-showで履歴確認できる
- generated folderをOpenCLIPで評価しmanifest保存できる
- 自動評価だけでgoldや学習データへ昇格しない
- 既存CIが成功する


---

# Phase 4 詳細設計: Best-of-N生成と学習フィードバックループ

## 35. 目的

同一条件から複数画像を生成し、複合評価で順位付けし、上位候補だけをReviewへ送る。
さらにReviewのApprove/Rejectを次回の評価・学習データ選定へ利用できる形で記録する。

## 36. Best-of-N

### 入力

- ComfyUI API Workflow
- generation prompt
- candidate count N
- top-k
- output folder
- scoring weights

### 出力

- candidate image paths
- per-image scores
- total score
- rank
- selected flag
- evaluation manifest
- selected review collection

### 初期生成方式

WorkflowをN回送信する。

ComfyUIのWorkflow自体へseedやbatch sizeを埋め込めるため、
Phase 4のManagerはWorkflow内部構造を決め打ちしない。
必要ならWorkflowテンプレート側でseed randomizationを設定する。

## 37. 複合評価

初期Composite score:

```text
total =
  semantic_weight * prompt_semantic_score
+ tag_weight * required_tag_score
+ preference_weight * learned_preference_score
```

### 37.1 Prompt semantic score

OpenCLIPを利用する。
CLIP系は画像特徴とテキスト特徴を正規化し、内積/類似度で候補を順位付けする用途に適している。

### 37.2 Required tag score

WD Taggerの出力タグと、指定required tagsの一致率。

```text
required_tag_score =
matched_required_tags / required_tags
```

required tagsが空の場合はこの項目を無効化する。

### 37.3 Learned preference score

Review履歴から学習した軽量な選好モデルのスコア。

Phase 4初期実装では、画像embeddingに対するApprove/Reject centroid方式とする。

```text
approve_centroid = mean(approved embeddings)
reject_centroid  = mean(rejected embeddings)

preference =
cos(image, approve_centroid) - cos(image, reject_centroid)
```

0..1へ正規化してComposite scoreへ投入する。

理由:
- 追加の大型学習が不要
- 少数のhuman reviewから利用可能
- 後からMLP/logistic regression/DPO系へ置換可能

## 38. Review Feedback Store

SQLite:

```text
data/feedback.sqlite3
```

### FeedbackRecord

- image_path
- decision: approved/rejected
- collection
- reviewed_at
- semantic_score
- composite_score
- embedding
- tags
- prompt

ManualReviewServiceがApprove/Reject時に記録する。

## 39. Candidate Ranking Manifest

JSONL:

```text
outputs/evaluations/best_of_<timestamp>.jsonl
```

各行:

- image_path
- semantic_score
- tag_score
- preference_score
- total_score
- rank
- selected
- prompt
- required_tags
- weights

## 40. Reviewへの選抜

Best-of-Nで上位top-kだけを

```text
datasets/review/generated_<timestamp>/
```

へコピーする。

原画像は生成output側に残す。
Review側には画像 + sidecar caption + ranking metadataを置く。

自動評価だけでgoldには送らない。

## 41. 学習フィードバック

初期ループ:

```text
generate N
  -> composite rank
  -> top-k to review
  -> human approve/reject
  -> feedback.sqlite3
  -> preference centroid refresh
  -> next best-of-N ranking
```

LoRA再学習用データへの反映は人間Approve済みgoldのみ。

つまり:

```text
automatic score != training truth
human approve -> gold -> training
```

## 42. CLI

```text
local-ai best-of-n \
  <workflow> \
  <output-folder> \
  "<prompt>" \
  --count 16 \
  --top-k 4 \
  --required-tag "blue hair" \
  --required-tag "1girl"

local-ai feedback-stats
```

## 43. Phase 4 Acceptance Criteria

- N回のComfyUI generationを起動できる
- 新規生成画像を候補として追跡できる
- OpenCLIP semantic scoreを計算できる
- WD Tagger required-tag一致率を計算できる
- Review履歴からpreference scoreを計算できる
- weighted compositeで順位付けできる
- top-kのみreviewへコピーできる
- approve/rejectがfeedback DBへ保存される
- goldへの昇格はhuman approveのみ
- CIが成功する


---

# Phase 5 詳細設計: Character Profiles と統合GUI

## 44. 目的

CLI中心の運用を、日常利用ではローカルWeb GUIへ移す。
CLIは自動化・デバッグ・スクリプト連携用として残す。

GUIの中心概念として汎用 `CharacterProfile` を導入する。

## 45. CharacterProfile

ヴェーラ等の特定キャラクター名をコードへ埋め込まない。

### Profile fields

```text
character_id
name
description
generation_prompt
negative_prompt
notes
created_at
updated_at
reference_images[]
```

保存先:

```text
data/characters/<character_id>/
  profile.json
  references/
    001.png
    002.png
    ...
```

### UI入力

- Character name
- Setting / description
- Generation prompt
- Negative prompt
- Notes
- Reference image upload (multiple)

## 46. Character Identity Score

参照画像群をOpenCLIP image embeddingへ変換し、L2-normalized centroidを作成する。

```text
reference centroid =
normalize(mean(reference embeddings))

identity cosine =
candidate embedding dot reference centroid

identity score =
(identity cosine + 1) / 2
```

OpenCLIP/CLIPは画像特徴を同一embedding空間へ射影でき、正規化特徴の内積をcosine similarityとして扱える。
Identity Scoreは人物認証ではなく、キャラクター参照画像との視覚・意味的な近さを順位付けする補助値として扱う。

### Composite score拡張

```text
total =
 semantic_weight   * semantic
+ tag_weight        * required_tags
+ preference_weight * human_preference
+ identity_weight   * character_identity
```

Character Profile未指定時はidentity weightを0にし、残りの重みを再正規化する。

## 47. 統合GUI

初期GUIはGradio Blocks + Tabs。

```text
local-ai gui
```

### Tabs

1. Dashboard
2. Characters
3. Writer
4. Image Generation
5. Image Collection
6. Text Collection
7. Dataset / Review
8. Training
9. Runs / Feedback

### Dashboard

- Ollama接続
- ComfyUI接続
- Character数
- review件数
- gold件数
- training run件数
- feedback stats

### Characters

- profile作成/更新
- profile一覧/選択
- reference画像upload
- current references gallery

### Writer

- prompt入力
- optional Character Profile
- optional RAG
- generated text表示

Character選択時は設定文をsystem/contextへ追加する。

### Image Generation

- Character Profile選択
- ComfyUI API Workflow JSON指定
- output folder
- prompt
- single submit
- generate-evaluate
- best-of-N
- count/top-k
- required tags
- ranking結果

Workflow内部のpromptノードIDはGUI側で決め打ちしない。
Phase 5ではProfileからprompt textを組み立てるが、Workflowへのprompt注入は次段階でtemplate mappingとして実装する。

### Image Collection

- query
- limit
- collect
- prepare
- semantic threshold
- tag/caption option
- reviewへ送る

### Text Collection

URLから本文を取得しMarkdownとしてknowledgeへ保存する。

初期AdapterはTrafilatura。

```text
URL
 -> fetch
 -> main-text extraction
 -> Markdown
 -> knowledge/collected/
 -> optional rag-index
```

TrafilaturaはWebページのmain text抽出とMarkdown出力に対応する。
JSレンダリング必須ページ等では取得できない場合があるため、失敗を明示する。

### Dataset / Review

既存Review UI機能を統合GUIへ内包する。

### Training

- dataset config
- base model
- output name
- train
- status

### Runs / Feedback

- training runs表示
- feedback stats
- recent feedback

## 48. GUI/Application分離

Gradio callback内へ直接業務ロジックを増やさない。

```text
UI
 -> Application Service
 -> Ports/Adapters
 -> Infrastructure
```

GUIは入力値の変換・表示のみ担当する。

## 49. Character Profile + Writer

Character選択時:

```text
system context:
CHARACTER PROFILE
Name: ...
Setting: ...
Notes: ...
```

通常RAGと併用可能。

## 50. Character Profile + Image Ranking

Best-of-Nに `character_id` を渡すとCharacterIdentityServiceを有効化する。

参照画像0枚の場合:
- identity termを無効化
- errorにはしない
- GUIで警告表示

## 51. Text Collection provenance

保存Markdown先頭に以下を付与する。

```yaml
---
source_url: ...
collected_at: ...
---
```

元URLを失わない。

## 52. Phase 5 Acceptance Criteria

- 任意名のCharacter Profileを作成できる
- 複数reference画像を登録できる
- Identity ScoreをBest-of-Nへ追加できる
- Character未指定でも従来動作が維持される
- 統合GUIを `local-ai gui` で起動できる
- GUIからWriterを利用できる
- GUIから画像収集を開始できる
- GUIからURL文章収集を行える
- GUIからBest-of-Nを実行できる
- GUIからReview approve/rejectできる
- GUIからTrainingを開始できる
- CLIは引き続き利用可能
- CIが成功する


---

# Phase 6 詳細設計: ComfyUI Workflow Template Injection

## 53. 目的

ComfyUI API Workflow JSONを毎回手編集せず、GUIからCharacter Profileと生成条件を選択するだけで
positive prompt / negative prompt / seed / LoRAを実行用Workflowへ注入できるようにする。

ComfyUIのAPI形式は、数値node IDをキーとし、各nodeが `class_type` と `inputs` を持つ実行グラフである。
テンプレート機構は元Workflowを破壊せず、実行前のdeep copyに対して指定inputだけを書き換える。

## 54. WorkflowTemplate

保存先:

```text
data/workflow_templates/<template_id>/
  template.json
  workflow_api.json
```

### Template fields

```text
template_id
name
source_workflow
bindings:
  positive_prompt:
    node_id
    input_name
  negative_prompt:
    node_id
    input_name
  seed:
    node_id
    input_name
  lora_name:
    node_id
    input_name
  lora_strength_model:
    node_id
    input_name
  lora_strength_clip:
    node_id
    input_name
created_at
updated_at
```

bindingsは空欄を許可する。
Character ProfileにLoRAがない場合、LoRA bindingが存在しても値は変更しない。

## 55. 自動検出

標準的なWorkflowについて以下を自動検出する。

### Positive / Negative

`class_type == KSampler` または名前に `KSampler` を含むnodeを探す。

```text
KSampler.inputs.positive = [positive_node_id, output_index]
KSampler.inputs.negative = [negative_node_id, output_index]
```

参照先nodeの `inputs.text` が存在する場合:

- positive_prompt -> positive node / text
- negative_prompt -> negative node / text

### Seed

KSamplerの `inputs.seed` がliteralの場合:

- seed -> KSampler / seed

### LoRA

`class_type` に `LoraLoader` / `LoRALoader` 相当を含むnodeを探し、存在するinputをbinding候補にする。

- lora_name
- strength_model
- strength_clip

Custom nodeではinput名が異なる場合があるため、GUIからnode ID / input nameを上書き可能とする。

## 56. Character Profile LoRA fields

Character Profileへ以下を追加する。

```text
lora_name
lora_strength_model
lora_strength_clip
```

LoRAを使用しないキャラクターは空欄。

## 57. Prompt Composition

実行時positive prompt:

```text
GUI prompt
+ CharacterProfile.generation_prompt
```

negative prompt:

```text
GUI negative prompt
+ CharacterProfile.negative_prompt
```

空文字は除外し、カンマ区切りで結合する。

## 58. Seed Strategy

GUI:

- Random
- Fixed
- Increment

### Random

candidateごとに64bit範囲内のrandom seedを生成。

### Fixed

全候補で指定seedを使う。
再現性検証向け。

### Increment

base seed + candidate index。

Best-of-N既定値はRandom。

## 59. Workflow Rendering

```text
stored API workflow
 -> deep copy
 -> inject positive prompt
 -> inject negative prompt
 -> inject seed
 -> inject LoRA
 -> validate bound node/input
 -> ComfyUI POST /prompt
```

元の `workflow_api.json` は変更しない。

binding先が存在しない場合は実行前に明示エラーとし、無言で無視しない。

## 60. GUI

Image Generation tabを以下へ変更する。

- Workflow Template dropdown
- Create/Edit Template section
- API Workflow JSON upload/path
- Analyze / Auto Detect
- detected node summary
- positive node/input
- negative node/input
- seed node/input
- LoRA node/input
- Save Template

生成部分:

- Character
- Template
- additional positive prompt
- additional negative prompt
- seed strategy
- seed
- single generation
- Best-of-N

これにより日常運用ではWorkflow JSON path入力を不要にする。

## 61. Best-of-N連携

BestOfNServiceへ `run_workflows(workflows: list[dict], ...)` を追加する。

WorkflowTemplateServiceがcandidate数分のrendered workflowを作成し、
BestOfNServiceはそれぞれを順番にComfyUIへ送信する。

## 62. CLI互換

既存の `image` / `best-of-n <workflow_path>` は残す。

追加:

```text
local-ai workflow-template-list
local-ai workflow-template-inspect <workflow.json>
local-ai workflow-template-render <template_id> ...
```

GUIを主経路とし、CLIは検証・自動化用。

## 63. Phase 6 Acceptance Criteria

- API Workflowから標準prompt/negative/seed/LoRA nodeを自動検出できる
- GUIからbindingを保存できる
- Character ProfileへLoRA設定を保存できる
- 元Workflowを変更せずrenderできる
- positive/negativeをCharacter Profileから注入できる
- seed strategyで候補ごとにseedを変更できる
- LoRA名とstrengthを注入できる
- Best-of-Nがrender済みworkflow群を利用できる
- Character未指定でもテンプレート生成できる
- 既存CLI workflow path方式も維持される
- CIが成功する


---

# Phase 7 詳細設計: ComfyUI /object_info によるBinding選択UI

## 64. 目的

Workflow Templateのbinding編集からnode ID / input nameの文字入力を廃止し、
ComfyUIサーバーが公開する `GET /object_info` のnode metadataを使ってDropdown選択にする。

ComfyUIの `/object_info` は利用可能な全node classについて以下を返す。

- display_name
- category
- python_module
- required inputs
- optional inputs
- input_order
- output types

Custom Nodeもserver側へ登録されていれば同じendpointに現れる。

## 65. ObjectInfo Adapter

`ComfyUIAdapter` に以下を追加する。

```python
object_info(node_class: str | None = None) -> dict
```

- node_classなし -> `GET /object_info`
- node_classあり -> `GET /object_info/{node_class}`
- HTTP errorは握りつぶさずUIへ伝える

## 66. Workflow Node Catalog

Workflow Template ServiceはAPI Workflow内の各nodeについて、
`class_type` をkeyに `/object_info` metadataと結合する。

GUI用node choice:

```text
<node id> · <display_name> [<class_type>]
```

補助情報:

- category
- python_module
- deprecated
- experimental

## 67. Input Catalog

node選択後、そのnodeについてbinding可能なinputだけDropdownへ出す。

候補は以下の交差集合を基本とする。

```text
workflow_node.inputs
INTERSECT
object_info.required + object_info.optional
```

理由:
- object_infoに存在してもAPI Workflowにまだliteral/inputとして存在しない値を
  勝手に新規挿入しない
- runtime rendering時のvalidationと一致させる

label例:

```text
text · STRING
seed · INT
strength_model · FLOAT
lora_name · COMBO
```

object_infoにmetadataがないCustom Node inputは、
Workflowに存在する限り `UNKNOWN` として候補に残す。

## 68. Dropdown依存更新

各bindingは:

```text
Node Dropdown
   -> node.change
Input Dropdown
```

の二段階。

対象:

- Positive prompt
- Negative prompt
- Seed
- LoRA name
- LoRA model strength
- LoRA CLIP strength

Analyze / Auto Detect時:
1. Workflowを解析
2. /object_info取得
3. 全Node Dropdown choices更新
4. 自動検出したnodeを初期選択
5. 選択nodeに対応するInput Dropdown choices更新
6. 自動検出したinputを初期選択

## 69. 接続不能時

ComfyUIが起動していない場合:

- Workflow自体のnode ID / class_type / existing inputからDropdownは構築する
- type/display_nameはfallback
- Statusへ `/object_info unavailable` を表示
- Template保存は可能

したがってGUI設定作業をComfyUI接続の有無へ完全依存させない。

## 70. 型ヒントによる候補強調

将来の自動推定に使うため、semantic bindingごとに期待型を持つ。

- prompt / negative -> STRING
- seed -> INT
- lora_name -> COMBO / STRING
- strength -> FLOAT

Phase 7ではDropdownのlabel表示とauto-detection補助に利用し、
Custom Nodeに対して型だけでbindingを勝手に確定しない。

## 71. Phase 7 Acceptance Criteria

- ComfyUIAdapterが /object_info を取得できる
- Workflow node一覧が表示名つきDropdownになる
- node選択でinput Dropdownが動的更新される
- required / optional input typeがlabelに出る
- Custom Nodeも候補になる
- /object_info接続失敗時もWorkflow由来fallbackが機能する
- Auto Detect結果がDropdown初期値へ反映される
- binding保存形式はPhase 6互換
- 既存テンプレートを読み込める
- CIが成功する


---

# Phase 8 詳細設計: COMBO Asset / Sampler Catalog

## 72. 目的

ComfyUI `/object_info` が返すCOMBO候補を利用し、以下を文字入力から実在候補Dropdownへ変更する。

- Character ProfileのLoRA
- Workflow Templateのcheckpoint binding
- Workflow Templateのsampler binding
- Workflow Templateのscheduler binding
- Image Generationのcheckpoint override
- Image Generationのsampler override
- Image Generationのscheduler override

## 73. COMBO形式

ComfyUI node metadataのinput specは複数形式を取り得るため、両方を扱う。

### Legacy COMBO

```json
[
  ["model-a.safetensors", "model-b.safetensors"]
]
```

### Explicit COMBO

```json
[
  "COMBO",
  {
    "options": ["model-a.safetensors", "model-b.safetensors"]
  }
]
```

Schema Serviceはどちらも

```python
list[str]
```

へ正規化する。

## 74. Binding追加

WorkflowTemplateのsemantic bindingへ以下を追加する。

- checkpoint_name
- sampler_name
- scheduler

標準自動検出:

### Checkpoint

`class_type` に `CheckpointLoader` を含むnodeを探し、
`ckpt_name` が存在すれば `checkpoint_name` bindingとする。

### Sampler / Scheduler

KSampler系nodeで:

- `sampler_name` -> sampler_name
- `scheduler` -> scheduler

## 75. Runtime Override

Workflow renderingへ以下を追加する。

```text
checkpoint_name
sampler_name
scheduler
```

値が空の場合はstored workflowの値を維持する。

Character ProfileのLoRAは従来通りCharacter側の設定を優先する。

## 76. Global LoRA Catalog

Character Profileは特定Workflowに依存しないため、
ComfyUI `/object_info` 全体からinput名 `lora_name` のCOMBO候補を収集する。

- 重複除去
- sort
- ComfyUI offline時は既存profile値を残す
- 候補外の既存値は削除しない

これによりCustom LoRA Loaderが独自class名でも `lora_name` COMBOを宣言していれば候補源にできる。

## 77. Template-specific COMBO Catalog

Image Generationでは選択中Templateのbindingから

```text
binding node_id
 -> workflow node class_type
 -> /object_info[class_type]
 -> binding input_name
 -> COMBO options
```

を解決する。

対象:

- checkpoint_name
- sampler_name
- scheduler

Template変更時にDropdown候補を更新する。

## 78. GUI

### Characters

`LoRA filename` TextboxをDropdownへ変更。

- choices: global LoRA catalog
- allow_custom_value: true
- 既存値が候補外でも保持可能

### Workflow Templates

binding editorへ追加:

- Checkpoint node / input
- Sampler node / input
- Scheduler node / input

Node/InputはPhase 7同様Dropdown。

### Image Generation

追加:

- Checkpoint override
- Sampler override
- Scheduler override

Template選択時にCOMBO候補をロード。

未指定ならWorkflow Template保存値をそのまま使う。

## 79. 型/候補抽出ルール

Schema Serviceはinputごとに以下を返せるようにする。

```text
type_label
combo_options[]
```

COMBOでないinputは `combo_options=[]`。

## 80. Offline behavior

ComfyUIが停止中:

- Character LoRA候補は空
- Image Generationのoverride候補は空
- 既存保存値は保持
- Workflow Template自体のrender/generation設定編集は可能
- statusへlive catalog unavailableを表示

## 81. Phase 8 Acceptance Criteria

- legacy/new COMBO形式の双方を解釈できる
- LoRA catalogを/object_infoから取得できる
- Character Profile LoRAがDropdownになる
- checkpoint bindingを自動検出できる
- sampler/scheduler bindingを自動検出できる
- Template保存形式に3 bindingを追加できる
- Image Generationにcheckpoint/sampler/scheduler Dropdownを表示できる
- Template選択で候補が動的更新される
- runtime workflowへoverrideを注入できる
- 候補外既存値を破壊しない
- CIが成功する


---

# Phase 9 詳細設計: Generation Presets

## 82. 目的

日常生成でCharacter / Workflow / Checkpoint / LoRA / 解像度 / Best-of-N / 評価条件を毎回選ばず、
用途単位のPresetを選ぶだけで生成条件を復元できるようにする。

例:

- ヴェーラ通常立ち絵
- ヴェーラ戦闘顔グラ
- セイラ歩行スプライト
- 汎用NPC立ち絵

特定キャラクター名はコードへ埋め込まない。

## 83. GenerationPreset

保存先:

```text
data/generation_presets/<preset_id>.json
```

fields:

```text
preset_id
name
character_id
workflow_template_id
checkpoint_name
sampler_name
scheduler
width
height
additional_positive_prompt
additional_negative_prompt
seed_strategy
seed
candidate_count
top_k
required_tags[]
semantic_weight
tag_weight
preference_weight
identity_weight
created_at
updated_at
```

Character未指定Presetも許可する。

## 84. Resolution Binding

WorkflowTemplateへ以下を追加する。

- width
- height

標準自動検出:

```text
class_type contains "Latent"
AND inputs.width exists
AND inputs.height exists
```

最初に見つかった該当nodeをwidth/height binding候補とする。

ComfyUI API WorkflowではEmptyLatentImage等のwidth/heightはliteral inputとして保存されるため、
runtime injectionで安全に差し替えられる。

## 85. Preset Load

Image GenerationでPresetを選択したら以下を一括反映する。

- Character
- Workflow Template
- Checkpoint
- Sampler
- Scheduler
- Width
- Height
- Positive prompt
- Negative prompt
- Seed strategy
- Seed
- Candidate count
- Top-k
- Required tags
- Composite ranking weights

Preset選択後も個別項目は編集可能。
編集はPreset自体を自動上書きしない。

## 86. Preset Save

GUIの現在値から:

- Save as new
- Update selected

を可能にする。

Preset名は必須。

保存時にCharacter/Templateが現在存在しなくてもIDは保持するが、
Load時にmissing warningを表示する。

## 87. Ranking Weight Override

Presetごとに複合評価weightを保持する。

```text
semantic_weight
tag_weight
preference_weight
identity_weight
```

Best-of-N実行時:

1. Preset/GUIのweightを使用
2. 無効軸を0にする
3. CompositeRankingService内で再正規化

これにより用途ごとに評価基準を変えられる。

例:

顔グラ:
```text
identity high
semantic medium
tags medium
preference low
```

衣装資料:
```text
semantic high
tags high
identity low
```

## 88. GUI

Image Generation上部:

```text
Generation Preset ▼
[Load] [Save New] [Update]
Preset Name
```

Preset load後は既存生成UIへ値を展開する。

Resolution:

```text
Width
Height
```

Evaluation:

```text
Semantic Weight
Tag Weight
Preference Weight
Identity Weight
```

## 89. PresetとCharacter LoRA

LoRA filename/strengthはCharacter Profile側を正本とする。

PresetはCharacter IDを保持し、実行時に最新Character ProfileのLoRA設定を読む。

理由:
- LoRA差し替え時に全Preset更新が不要
- Character identityとLoRA設定を一箇所で管理できる

## 90. Runtime

```text
Preset
 + Character Profile
 + Workflow Template
 + GUI overrides
    ↓
render_many()
    ↓
checkpoint / sampler / scheduler
width / height
prompt / negative
seed
LoRA
    ↓
ComfyUI
    ↓
Best-of-N ranking using preset weights
```

## 91. Phase 9 Acceptance Criteria

- GenerationPresetを作成/更新/一覧取得できる
- PresetでCharacter/Template/モデル条件を復元できる
- width/height bindingを自動検出できる
- width/heightをruntime Workflowへ注入できる
- Presetでcandidate count/top-kを復元できる
- required tagsを復元できる
- 4評価weightをPresetごとに保存できる
- Best-of-NがPreset由来weightを利用できる
- Character LoRAは最新Profile値を利用する
- 既存Preset以外の手動生成も維持される
- CIが成功する
