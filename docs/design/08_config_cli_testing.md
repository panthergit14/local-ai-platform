# 詳細設計 08: Config / CLI / Testing

## 1. Config

設定追加時は `config.example.yaml` を同じ変更で更新する。
ローカル `config.yaml` はGit除外。

load時は `config.example.yaml` の値を再帰的にdefaultとして読み込み、
既存 `config.yaml` の値でoverrideする。これにより新しい性能設定を追加しても、
古いローカルconfigへ不足キーを手動転記せず安全に継承できる。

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


## 6. Performance profile

高性能ローカルPCでは、速度と精度の両立を優先した `high_performance` profile を既定とする。

想定基準:

- NVIDIA CUDA GPU
- 16GB級VRAM
- 20 core / 28 thread級CPU
- 32GB RAM
- NVMe SSD

### 6.1 OpenCLIP

- CUDAを優先
- 複数画像をbatchでencodeする
- text embeddingはquery単位で1回だけ計算する
- CUDAではTF32を許可する
- model自体はfp32を維持し、精度低下を抑える

### 6.2 WD Tagger

- ONNX Runtime CUDAExecutionProviderを優先
- 利用不能時はCPUExecutionProviderへfallback
- folder taggingではbatch inferenceを使う

### 6.3 Captioner

- CUDAを優先
- folder captionではbatch generationを使う
- inference_modeを使用する
- dtypeはconfigで選択可能とし、既定はbf16

### 6.4 Training

sd-scriptsには高性能profileとして以下を追加する。

- bf16 mixed precision
- SDPA
- cache_latents
- cache_latents_to_disk
- persistent_data_loader_workers
- max_data_loader_n_workers

Windowsではworker再生成コストを避けるためpersistent workerを使う。

### 6.5 Fallback

GPU関連機能が利用不能な場合は明示的にCPUへfallbackし、アプリ全体を起動不能にしない。
