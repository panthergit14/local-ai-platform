# 詳細設計 09: Preset Bundle / Asset Set

## 1. 目的

複数Generation Presetの順序を再利用可能なまとまりとして保存する。

例:

```text
Character Asset Set
  1. normal portrait preset
  2. battle face preset
  3. walk sprite preset
```

毎回Presetを複数選択せず、Asset Setを1つ選んでGeneration Queueへ展開できるようにする。

## 2. 永続化

```text
data/preset_bundles/<bundle_id>.json
```

fields:

- bundle_id
- name
- description
- category
- tags[]
- preset_ids[]
- created_at
- updated_at

`preset_ids` は順序を保持する。

## 3. 正本

BundleはPreset設定内容を複製しない。

```text
Bundle
 -> ordered preset IDs
 -> current GenerationPreset JSON
```

理由:

- Preset修正をBundleへ自動反映
- Character LoRAやWorkflow変更の二重管理を避ける
- Bundle JSONを小さく保つ

## 4. Missing Preset

Bundle内Presetが削除・欠損している場合:

- Bundle自体は読み込める
- GUIへmissing warningを表示
- Queue enqueue時は明示エラー
- 残存Presetだけを無言で実行しない

順序付きAsset Setの意味を壊さないため。

## 5. Bundle分類

- category: 大分類。例 character-assets / npc-assets / environment
- tags: 検索用。例 vera / playable / full-set
- description: Bundle用途の説明

## 6. GUI

独立タブ **Asset Sets** を追加する。

編集:

- Bundle
- Name
- Description
- Category
- Tags
- Ordered presets
- Save as new
- Update selected

Preset順序はGUI上の選択順をそのまま保存する。
初期実装ではDropdown multiselectの選択順を利用する。

Queue連携:

- Add Asset Set to Queue
- 選択BundleのPresetを保存順でGeneration Queueへ追加
- 1回の追加を同一batch_idとして扱う

## 7. Generation Queue連携

```text
Asset Set
 -> preset_ids ordered
 -> GenerationQueueService.enqueue()
 -> QueueItem(position...)
```

Queue実行ロジックは既存と共通化し、Bundle専用実行器を作らない。

## 8. 更新ルール

Preset内容変更:
- Bundle更新不要

Preset ID変更/削除:
- Bundleはmissing状態
- ユーザーがBundleを修正

Bundle内順序変更:
- Bundle JSONのみ更新

## 9. Acceptance Criteria

- Bundleを作成/更新/一覧取得できる
- category/tags/descriptionを保存できる
- ordered preset_idsを保持できる
- Bundleを1操作でQueueへ展開できる
- Queue上でPreset順序が維持される
- missing Presetを明示エラーにできる
- GUIから作成/編集/enqueueできる
- CIが成功する
