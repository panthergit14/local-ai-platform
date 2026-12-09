# 00. 全体設計

## 1. 目的

本リポジトリは、ローカル環境で動作する生成AI基盤を、次の3系統に分離して構築する。

1. **Collector / Training Manager**
   - 文章・画像の収集
   - 出典・ライセンス情報の保存
   - データ品質検査
   - 重複排除
   - 自動タグ付け・キャプション
   - 学習データセット生成
   - LoRA学習の起動と成果物管理

2. **Writer AI**
   - ローカルLLMによる文章生成
   - 将来的なRAG連携
   - プロジェクト設定・世界観・キャラクター資料の参照
   - 必要に応じたLoRA/QLoRA等の追加学習

3. **Image AI**
   - ComfyUIを中心としたローカル画像生成
   - Base model / Character LoRA / Style LoRA / Clothing LoRA の分離
   - Workflow JSONによる再現可能な生成
   - 将来的な生成結果の自動評価と再学習ループ

## 2. 設計方針

### 2.1 責務を分離する

1つの巨大なプログラムに収集・生成・学習を詰め込まず、各機能を独立したモジュールとして持つ。

```text
User / CLI
   |
   v
Application Layer
   |
   +-- Collector Service
   +-- Writer Service
   +-- Image Service
   +-- Training Service
   |
   v
Adapters
   |
   +-- Openverse
   +-- Ollama
   +-- ComfyUI
   +-- sd-scripts
```

外部ツール固有の処理をAdapter層へ閉じ込めることで、将来的に以下を差し替えやすくする。

- Openverse -> 別の許諾済みデータソース
- Ollama -> LM Studio / llama.cpp / vLLM
- ComfyUI -> 別の画像推論バックエンド
- sd-scripts -> Diffusers trainer / 別学習基盤

### 2.2 設定をコードから分離する

モデル名、URL、閾値、学習条件、データ保存先などは原則として `config.yaml` に置く。

秘密情報は `.env` に分離し、Gitへコミットしない。

### 2.3 データの状態を明示する

データセットは以下の段階に分ける。

```text
raw
  |
  v
review
  |   |  -> rejected
  v
gold
```

- `raw`: 収集直後
- `review`: 自動検査を通過した候補
- `gold`: 人間が正解と確認した基準データ
- `rejected`: 重複・破損・低品質・不適合

自動処理だけで `gold` に昇格させない。

### 2.4 出典・ライセンスを追跡可能にする

各収集画像には可能な限り以下を保存する。

- 元画像URL
- 元ページURL
- 提供元
- 作者
- ライセンス
- ライセンスURL
- 収集日時
- 検索語
- 自動判定結果

これにより後から削除・再構築・利用可否確認を行えるようにする。

### 2.5 学習対象を分ける

画像LoRAは少なくとも以下を別管理する。

```text
Character LoRA
Style LoRA
Clothing / Asset LoRA
```

キャラクター同一性、画風、衣装概念を混在させない。

## 3. システム構成

```text
local-ai-platform/
├── docs/
│   ├── 00_overall_design.md
│   ├── 01_detailed_design.md
│   └── adr/
├── src/
│   └── local_ai/
│       ├── application/
│       ├── domain/
│       ├── adapters/
│       └── infrastructure/
├── scripts/
├── training/
│   └── configs/
├── workflows/
├── datasets/
│   ├── raw/
│   ├── review/
│   ├── gold/
│   ├── rejected/
│   └── metadata/
├── tests/
├── config.example.yaml
├── .env.example
├── requirements.txt
├── pyproject.toml
└── README.md
```

## 4. 技術選定

### 4.1 文章生成

初期バックエンドは **Ollama**。

理由:
- ローカルAPIが単純
- モデル差し替えが容易
- CLIとHTTP APIの両方が使える

将来的にはWriter Adapterを差し替え可能とする。

### 4.2 画像生成

初期バックエンドは **ComfyUI**。

理由:
- WorkflowをJSONとして保存可能
- LoRAやControlNet等を組み合わせやすい
- API経由で自動実行可能

### 4.3 画像収集

初期データソースは **Openverse API**。

理由:
- 出典・ライセンス情報を伴う検索が可能
- API経由で自動化しやすい

無差別スクレイピングは初期実装に含めない。

### 4.4 画像学習

初期学習バックエンドは **kohya-ss/sd-scripts**。

公式ドキュメントでは `train_network.py` と `.toml` のデータセット定義を利用でき、LoRA学習・複数データセット・サブセット別設定に対応している。

## 5. 拡張性のためのルール

### 5.1 新しい外部サービスを追加する場合

DomainやApplication層へ直接HTTP処理を書かない。

Adapterを追加し、Interface越しに利用する。

### 5.2 設定項目を追加する場合

- デフォルト値を `config.example.yaml` に追記
- コード内に固定値を散らさない
- 設計変更が大きい場合はADRを追加

### 5.3 学習方式を追加する場合

Trainer Interfaceを実装する。

例:

```text
SdScriptsTrainer
DiffusersTrainer
FutureTrainer
```

### 5.4 データフォーマットを変更する場合

Metadata schemaのバージョンを上げる。

既存データを壊さず移行できるようにMigrationを用意する。

## 6. 非機能要件

### 保守性

- 1ファイル1責務を優先
- 関数・クラスは小さく保つ
- 外部API依存をAdapterへ隔離
- READMEより詳細な仕様はdocsへ置く

### 可観測性

初期段階から以下をログへ残す。

- 処理開始/終了
- 対象件数
- 成功件数
- 失敗件数
- エラー理由
- 外部APIレスポンス異常

### 再現性

生成・学習時は以下を保存できる構造とする。

- 使用モデル
- LoRA
- Workflow
- Prompt
- Seed
- 設定
- 学習データセットVersion

## 7. セキュリティ・運用

Gitへコミットしないもの:

- `.env`
- API token
- モデル本体
- LoRA成果物
- 大量の収集画像
- private dataset
- ComfyUI生成物

## 8. 初期マイルストーン

### Phase 1

- 設計文書
- CLI
- config loader
- Ollama接続
- Openverse検索/収集
- 画像基本検査
- pHash重複排除
- ComfyUI API呼び出し
- sd-scripts起動ラッパー

### Phase 2

- CLIP意味類似度
- WD Tagger
- VLM Caption
- review -> gold 管理UI/CLI
- RAG

### Phase 3

- 自動評価
- 自動学習ループ
- 学習Run管理
- モデル比較
- Web UI

## 9. 設計変更の管理

大きな判断は `docs/adr/` に記録する。

例:

```text
ADR-0001: Ollamaを初期Writer backendに採用
ADR-0002: ComfyUIをImage backendに採用
ADR-0003: Dataset lifecycleをraw/review/gold/rejectedに分離
```

この文書は固定仕様ではなく、実装とともに更新する。
