# 詳細設計 07: Generation Queue

## 1. 目的

複数Generation Presetを選択し、順番に実行する。

例:

```text
character asset set
  1. normal portrait
  2. battle face
  3. walk sprite
```

## 2. 永続化

SQLite:

```text
data/generation_queue.sqlite3
```

### QueueItem

- queue_item_id
- batch_id
- position
- preset_id
- preset_name_snapshot
- status
- created_at
- started_at
- finished_at
- result_summary
- error

status:

- queued
- running
- succeeded
- failed
- cancelled

## 3. Batch

1回の「選択PresetをQueueへ追加」をbatchとして扱う。
Asset SetをQueueへ追加した場合も、そのBundleの全Presetを同一batchへ展開する。
batch内のposition順に実行する。

## 4. 実行

初期実装はローカル逐次実行。

```text
queued item
 -> load current preset
 -> load current character/template
 -> render workflows
 -> ComfyUI POST /prompt
 -> wait/evaluate
 -> review top-k
 -> mark succeeded/failed
 -> next item
```

ComfyUIの `POST /prompt` 自体もサーバー実行queueへ追加される。Queue Serviceはアプリ側の「Preset単位の作業列」を管理する。

## 5. Failure policy

1 item失敗時:

- itemをfailed
- error保存
- デフォルトでは次itemへ継続

`stop_on_error` optionで停止可能。

## 6. GUI

Generation Queueタブ:

- category filter
- purpose filter
- tags filter
- Preset multi-select
- Add to Queue
- Asset Setからの一括enqueue
- Queue table
- Run queued
- Clear completed
- stop_on_error

通常生成画面とは分離する。

## 7. Concurrency

初期値は1。
GPU競合を避けるためGeneration Queueは逐次実行する。

Gradio側も生成queue eventのconcurrency_limitを1にする。

## 8. Acceptance Criteria

- Presetへcategory/tags/purposeを保存できる
- 複数Presetをposition付きでenqueueできる
- QueueをSQLiteへ永続化できる
- queued -> running -> succeeded/failedを記録できる
- preset順にBest-of-N生成を実行できる
- 失敗時継続/停止を選べる
- GUIからQueueを追加/実行/確認できる
- CIが成功する
