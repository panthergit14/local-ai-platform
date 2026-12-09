# 01. 詳細設計 Index

このファイルは詳細設計の入口のみを担当する。

旧版ではPhaseごとの仕様を1ファイルへ追記していたが、実装拡張に伴い肥大化したため、責務別設計へ分割した。

## 詳細設計

1. [Architecture](design/01_architecture.md)
   - Layer / package / dependency rule

2. [Collection / RAG](design/02_collection_rag.md)
   - 画像・文章収集
   - provenance
   - RAG

3. [Dataset / Review / Training](design/03_dataset_training.md)
   - raw/review/gold/rejected
   - metadata
   - human review
   - training runs

4. [Character / Evaluation / Feedback](design/04_character_evaluation.md)
   - Character Profile
   - Identity Score
   - Best-of-N
   - Preference feedback

5. [ComfyUI Workflow Templates](design/05_comfyui_workflows.md)
   - bindings
   - /object_info
   - COMBO
   - runtime injection

6. [GUI / Generation Presets](design/06_gui_presets.md)
   - Gradio GUI
   - Preset
   - category / purpose / tags

7. [Generation Queue](design/07_generation_queue.md)
   - multi-preset queue
   - persisted status
   - sequential execution

8. [Config / CLI / Testing](design/08_config_cli_testing.md)
   - config
   - CLI
   - CI
   - docs update policy

9. [Preset Bundle / Asset Set](design/09_asset_sets.md)
   - ordered preset bundles
   - reusable asset sets
   - queue expansion

## 更新ルール

今後はPhase番号を増やして本ファイルへ長文追記しない。

新機能が既存責務に属する場合:
- 対応する `docs/design/*.md` を修正

新しい独立責務の場合:
- `docs/design/` に新しい詳細設計を追加
- 本Indexへリンク追加

システム境界自体が変わる場合:
- `docs/00_overall_design.md` も更新

大きな設計判断:
- `docs/adr/` へADR追加
