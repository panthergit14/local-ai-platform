# Architecture Decision Records

大きな設計判断の理由・代替案・結果を記録する。

## Index

1. [Phase 2 vision and local RAG](0001-phase2-vision-and-local-rag.md)
2. [Review / run registry / generated evaluation](0002-phase3-review-runs-evaluation.md)
3. [Best-of-N and human preference feedback](0003-best-of-n-feedback.md)
4. [Character Profiles and integrated GUI](0004-character-profiles-and-gui.md)
5. [ComfyUI Workflow Templates](0005-comfyui-workflow-templates.md)
6. [ComfyUI object_info bindings](0006-comfyui-object-info-bindings.md)
7. [Live COMBO catalogs](0007-comfyui-live-combo-catalogs.md)
8. [Generation Presets](0008-generation-presets.md)
9. [Responsibility-based design docs and Generation Queue](0009-design-docs-and-generation-queue.md)
10. [Preset Bundles as ordered references](0010-preset-bundles-as-ordered-references.md)

## Rule

ADRは「現在の詳細仕様」ではなく、「なぜその判断をしたか」を残す。

- 現在のシステム境界: `docs/00_overall_design.md`
- 現在の詳細仕様: `docs/design/*.md`
- 大きな判断の履歴: `docs/adr/*.md`

既存ADRの履歴を消すより、方針変更時は新しいADRで置き換え理由を残す。

各ADRは原則として以下を持つ。

- Status
- Context
- Decision
- Rationale
- Consequences
- Alternatives / Future options
