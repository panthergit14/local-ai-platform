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


## 7. Large Dataset Export

Hugging Face等の外部datasetをsd-scripts向け画像 + caption sidecarへ展開する処理は、
再生成可能な前処理として扱い、dataset本体はGit管理しない。

### 7.1 Execution model

大量画像のdecode / convert / encodeはGPU前提にせず、CPU + NVMeを優先する。

- PyArrow Parquet reader: `use_threads=True`
- Pillow: separate Image objectsをThreadPoolExecutorで並列処理
- default workers: 12
- default batch size: 256
- WebP quality: 95
- WebP method: 0 (speed-first)

workers / batch size / quality / methodはCLI optionで上書きできる。

### 7.2 Resume / failure handling

- image + captionが両方存在するrowはskip
- imageだけ存在する場合はcaptionのみ補完可能
- captionだけ存在する場合はimageを生成する
- 1画像のdecode/encode失敗で全exportを停止しない
- failed itemはid / shard / errorを標準出力へ表示する
- 再実行により未完了分だけ継続できる

### 7.3 Progress

export中は以下を表示する。

- current shard / total shards
- total rows
- already complete
- newly exported
- failed
- images/sec
- elapsed
- ETA

### 7.4 curated-danbooru-2026

既定script:

`tools/export_curated_danbooru.py`

既定入力:

`datasets/hf/curated-danbooru-2026`

既定出力:

`datasets/training/curated_danbooru_2026`

出力:

```text
<booru_id>.webp
<booru_id>.txt
```

captionにはdatasetの `prompt` を使用する。


## 8. Large Domain LoRA Profile

数十万枚以上のアニメ系datasetでは、character LoRAとは分けてdomain LoRA profileとして扱う。

RTX 4060 Ti 16GB基準の初期profile:

- target: SDXL
- trainer: sdxl_train_network.py
- resolution: 1024
- batch_size: 1
- enable_bucket: true
- num_repeats: 1
- network_dim: 64
- network_alpha: 32
- optimizer: AdamW8bit
- learning_rate: 1e-4
- unet_lr: 1e-4
- text_encoder_lr: 5e-6 5e-6 (current multi-value CLI form)
- lr_scheduler: cosine
- lr_warmup_steps: 500
- max_train_epochs: 1
- gradient_checkpointing: enabled
- bf16 mixed precision
- SDPA
- latent cache to disk
- persistent data loader workers

text encoderは完全停止せず、低lrで維持する。
大量datasetではrepeatsを増やさず、まず1 epoch相当で品質確認する。

### 8.1 Extensibility

追加datasetは同じTOMLへsubsetとして追加する。

各subsetは:

- image_dir
- num_repeats
- optional caption_prefix
- optional token warmup / dropout policy

を個別に持てる。

dataset追加時は既存画像を混ぜ直すのではなく、新しいsubsetを追加し、比率はnum_repeatsで調整する。

### 8.2 Precision / speed policy

品質優先のため以下をdefaultにしない:

- fp8 base
- full_bf16
- aggressive quantization
- text encoder cache

text encoder cacheはText Encoder LoRAを学習しない場合のみopt-inとする。


## 9. Training Profile Separation

共通高速化と用途別profileを分離する。

共通:

- mixed precision
- SDPA
- latent cache
- DataLoader worker policy
- accelerate launcher

profile:

- trainer script
- network rank / alpha
- optimizer
- learning rate
- scheduler
- epochs

これにより、SD1.x/2.x character LoRAとSDXL domain LoRAへ同じ学習条件を誤適用しない。


### 7.5 Export integrity

大量dataset exportでは、既存ファイルの存在だけでは完了判定しない。

- 既存画像は Pillow `Image.verify()` で検証する
- verify失敗時は破損画像として再exportする
- 画像は一時ファイルへ書き、close後に `Path.replace()` で確定する
- captionも一時ファイル経由で確定する
- interrupted writeによりpartial outputを残しにくくする

training開始前には全画像を検証可能なvalidation scriptを提供し、
破損画像と対応sidecarを隔離または再生成できるようにする。
