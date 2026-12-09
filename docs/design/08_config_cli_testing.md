# 詳細設計 08: Config / CLI / Testing

## 1. Config

設定追加時は `config.example.yaml` を同じ変更で更新する。
ローカル `config.yaml` はGit除外。

主な永続パス:

- datasets
- metadata
- characters
- workflow_templates
- generation_presets
- feedback DB
- training runs DB
- generation queue DB
- RAG DB

## 2. CLI

GUIを日常経路、CLIを自動化/デバッグ経路とする。
既存コマンド互換をできる限り維持する。

## 3. Error policy

recoverable item failureは記録して継続。
設定破損、必須外部サービス接続不能等は明示エラー。

## 4. CI

軽量CIでは外部モデルdownloadを行わない。

必須:

- compile
- pytest
- ruff

外部サービス統合テストは通常Unit/CIから分離する。

## 5. Documentation update rule

変更時:

- システム境界 -> overall design
- 詳細責務 -> 対応する `docs/design/*.md`
- 大きな判断 -> ADR
- GUI/CLI利用方法 -> root README
- docs構成変更 -> `docs/README.md`

巨大な単一詳細設計へ追記し続けない。
