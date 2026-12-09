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
