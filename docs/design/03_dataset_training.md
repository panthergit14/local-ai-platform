# 詳細設計 03: Dataset / Review / Training

## 1. Dataset lifecycle

```text
raw -> review -> gold
         └-----> rejected
```

- raw: 収集直後
- review: 自動選別後の人間確認候補
- gold: 人間Approve済み
- rejected: 重複/品質/意味不一致/人間Reject

## 2. Metadata

JSONL provenanceを保持し、移動時にMetadataStoreでlocal_path/statusを同期する。

`metadata-sync` は過去データの配置とmetadataを再照合する。

## 3. Review

Review UIで:

- Gallery
- caption/tags編集
- Approve -> gold
- Reject -> rejected/manual

Approve/RejectはFeedbackStoreへ保存する。

## 4. Training

sd-scriptsをTrainer Adapter経由で起動する。

TrainingRunRegistry(SQLite)で:

- queued
- running
- succeeded
- failed

を追跡する。

## 5. 原則

自動スコアのみでgoldへ昇格しない。
再学習の正本は人間Approve済みgoldとする。


## 6. Bulk Review Workspace

大量画像のReviewでは全件を一度にGalleryへ読み込まず、ページングされたReview Workspaceを使用する。

### 6.1 Selection model

Galleryのクリックを単一画像のpreviewだけでなく選択toggleとして扱う。

UI State:

- current page paths
- selected paths
- current preview path
- page number
- page size
- text filter

選択済み画像はGallery captionへ `[SELECTED]` を付与する。

### 6.2 Paging / filtering

Review collectionは以下で絞り込む。

- collection
- filename / caption substring
- page size: 25 / 50 / 100 / 200
- page number

全件を一括でUIへ渡さず、現在ページだけGalleryへ表示する。

### 6.3 Bulk selection

操作:

- Select page
- Clear selection
- Invert page selection

選択状態はページ移動後も保持する。ただしcollection変更時はclearする。

### 6.4 Bulk review actions

選択した複数画像に対して:

- Approve selected -> gold
- Reject selected

を実行できる。

各画像の既存caption sidecarを保持してManualReviewServiceへ渡す。
1件で失敗しても残りを継続し、成功件数 / 失敗件数をStatusへ表示する。

単一画像のcaption編集付きApprove/Rejectも維持する。

### 6.5 Safety / scale

- bulk actionは明示的に選択されたpathsだけを対象とする
- collection全件を暗黙にApprove/Rejectしない
- current pageとselected countを常時表示する
- 大規模collectionでGalleryへ全件を渡さない

### 6.6 Acceptance Criteria

- Galleryクリックで複数画像をtoggle選択できる
- 選択状態がcaptionに視覚表示される
- page sizeとpage移動を操作できる
- filename/caption filterが使える
- Select page / Clear / Invertが使える
- 選択画像を一括Approve/Rejectできる
- single-image Preview / caption edit / Approve / Rejectを維持する
- collection変更時にselectionがclearされる
- CIが成功する
