# 詳細設計 02: Collection / RAG

## 1. 画像収集

```text
query
 -> OpenverseAdapter
 -> download
 -> decode/resolution validation
 -> datasets/raw/<collection>
 -> provenance JSONL
```

保存する主情報:

- source URL
- landing page
- creator
- license
- query
- collected_at
- local_path
- status

## 2. 自動前処理

```text
raw
 -> pHash dedup
 -> OpenCLIP semantic filter
 -> WD Tagger
 -> optional caption
 -> review
```

自動処理のみでgoldへ昇格しない。

## 3. Text Collection

URL本文をTrafilaturaで抽出しMarkdown化する。

```text
URL
 -> main text extraction
 -> knowledge/collected/*.md
 -> optional RAG index
```

Markdown先頭にsource_url / collected_atを残す。

## 4. RAG

```text
Markdown/TXT
 -> chunk
 -> Ollama embedding
 -> SQLiteVectorStore
 -> cosine top-k
 -> Writer context
```

初期対象は `.md` / `.txt`。

## 5. CLI/GUI

CLIは自動化用に維持し、通常利用は統合GUIを主経路とする。
