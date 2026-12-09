# Documentation Index

このフォルダを設計・変更確認の入口とする。

## Core design

1. [00. 全体設計](00_overall_design.md)
   - システム境界
   - 技術選定
   - 拡張方針
   - 非機能要件

2. [01. 詳細設計](01_detailed_design.md)
   - Phase 1のモジュール構成
   - Domain / Port / Adapter
   - データフロー
   - CLI
   - Error policy
   - Test strategy

3. [ADR](adr/README.md)
   - 大きな設計判断の履歴

## Editing rule

実装を変更するときは、影響範囲に応じて以下を同じPRで更新する。

- CLIや使い方 -> README.md
- 設定 -> config.example.yaml + 詳細設計
- 責務や境界 -> 全体設計 + 詳細設計
- 大きな技術判断 -> ADR
- 新しい外部サービス -> Adapter + Port + docs

設計文書とコードが乖離した状態を長期間残さない。
