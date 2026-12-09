# Documentation Index

このフォルダを設計・変更確認の入口とする。

## Core

1. [00. 全体設計](00_overall_design.md)
   - システム境界
   - 現行サブシステム
   - 非機能要件
   - 実装段階

2. [01. 詳細設計 Index](01_detailed_design.md)
   - 責務別詳細設計への索引

## Detailed design

- [01 Architecture](design/01_architecture.md)
- [02 Collection / RAG](design/02_collection_rag.md)
- [03 Dataset / Review / Training](design/03_dataset_training.md)
- [04 Character / Evaluation / Feedback](design/04_character_evaluation.md)
- [05 ComfyUI Workflow Templates](design/05_comfyui_workflows.md)
- [06 GUI / Generation Presets](design/06_gui_presets.md)
- [07 Generation Queue](design/07_generation_queue.md)
- [08 Config / CLI / Testing](design/08_config_cli_testing.md)
- [09 Preset Bundle / Asset Set](design/09_asset_sets.md)

## ADR

[ADR Index](adr/README.md)

ADRは「なぜその方式を選んだか」を記録する。
詳細設計は「現在どう動くか」を記録する。

## Editing rule

実装変更と同じ変更単位で設計も更新する。

- システム境界 -> 00_overall_design.md
- 機能仕様 -> 対応する design/*.md
- CLI/GUI利用方法 -> root README.md
- config -> config.example.yaml + 対応design
- 大きな技術判断 -> adr/
- 新しい独立責務 -> designへ新規MD + Index更新

巨大な単一詳細設計へ追記し続けない。
