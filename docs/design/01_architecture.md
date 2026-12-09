# 詳細設計 01: Architecture

## 1. 目的

本書はパッケージ境界・依存方向・主要Application Serviceの責務を定義する。
機能固有仕様は同階層の各詳細設計へ分離する。

## 2. Layer

```text
UI / CLI
  ↓
Application Services
  ↓
Domain Ports / Models
  ↓
Adapters / Infrastructure
  ↓
Ollama / ComfyUI / Openverse / sd-scripts / filesystem / SQLite
```

依存方向は上から下のみとする。UI callbackに業務ロジックを集約しない。

## 3. Package

```text
src/local_ai/
├── application/
├── domain/
├── adapters/
├── infrastructure/
└── ui/
```

### application

ユースケースを組み立てる。

- CollectService
- SemanticFilterService
- ReviewService
- ManualReviewService
- RagService
- TrainingService
- BestOfNService
- CompositeRankingService
- PreferenceService
- CharacterIdentityService
- WorkflowTemplateService
- GenerationPresetService
- GenerationQueueService

### domain

外部実装から独立したProtocol/Model。

### adapters

外部API/モデル固有処理。

- Openverse
- Ollama
- ComfyUI
- sd-scripts
- OpenCLIP
- WD Tagger
- Transformers Captioner
- Trafilatura

### infrastructure

永続化、設定、SQLite、JSONファイル管理等。

## 4. 変更ルール

- 外部API仕様変更: Adapter + 対応詳細設計を更新
- ユースケース変更: Application Service + 対応詳細設計を更新
- 永続形式変更: Infrastructure + schema/migration記述を更新
- UI変更: UI詳細設計を更新
- システム境界変更: `docs/00_overall_design.md` も更新
- 大きな設計判断: ADR追加

## 5. ファイルサイズ

- 1ファイル300行を目安に分割検討
- GUIは画面定義とBackend Facadeを分離
- 詳細設計も1テーマ1ファイルを原則とする
