# 詳細設計 04: Character / Evaluation / Feedback

## 1. Character Profile

```text
data/characters/<character_id>/
  profile.json
  references/
```

保存:

- name
- description
- generation_prompt
- negative_prompt
- notes
- LoRA name/strength
- reference images

特定キャラクター名をコードへ埋め込まない。

## 2. Character Identity Score

reference画像群をOpenCLIP embedding化し、normalized centroidを作る。

```text
identity = mapped_cosine(candidate, reference_centroid)
```

人物認証ではなく、登録参照画像との相対的な視覚類似度として利用する。

## 3. Composite Ranking

```text
total =
 semantic_weight * semantic
+ tag_weight * required_tags
+ preference_weight * preference
+ identity_weight * identity
```

利用不能な軸はweight 0として残りを再正規化する。

## 4. Human Preference

Approve/Reject画像のOpenCLIP embedding centroid差を軽量Preference Scoreとして使う。

## 5. Best-of-N

複数候補を生成しComposite scoreで順位付けする。
top-kだけをreviewへコピーし、元生成物は保持する。
