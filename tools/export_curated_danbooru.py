from pathlib import Path
import io

import pyarrow.parquet as pq
from PIL import Image

source = Path(r"datasets\hf\curated-danbooru-2026")
output = Path(r"datasets\training\curated_danbooru_2026")
output.mkdir(parents=True, exist_ok=True)

processed = 0
skipped = 0
failed = 0

parquet_files = sorted(source.glob("*.parquet"))

print(f"Found {len(parquet_files)} parquet shards")

for shard_index, parquet_path in enumerate(parquet_files, 1):
    print(
        f"[{shard_index}/{len(parquet_files)}] "
        f"Reading: {parquet_path.name}"
    )

    parquet = pq.ParquetFile(parquet_path)

    for batch in parquet.iter_batches(batch_size=128):
        table = batch.to_pydict()

        images = table["image"]
        prompts = table["prompt"]
        ids = table["booru_id"]

        for image_bytes, prompt, booru_id in zip(
            images,
            prompts,
            ids,
        ):
            stem = str(booru_id)

            image_path = output / f"{stem}.webp"
            caption_path = output / f"{stem}.txt"

            # 既に正常に変換済みならスキップ
            if image_path.exists() and caption_path.exists():
                skipped += 1
                continue

            try:
                image = Image.open(
                    io.BytesIO(image_bytes)
                ).convert("RGB")

                image.save(
                    image_path,
                    "WEBP",
                    quality=95,
                )

                caption_path.write_text(
                    str(prompt),
                    encoding="utf-8",
                )

                processed += 1

                if processed % 1000 == 0:
                    print(
                        f"New: {processed} | "
                        f"Skipped: {skipped} | "
                        f"Failed: {failed}"
                    )

            except Exception as exc:
                failed += 1
                print(
                    f"FAILED: shard={parquet_path.name} "
                    f"id={booru_id} "
                    f"error={exc}"
                )

print()
print("Done")
print(f"Newly exported: {processed}")
print(f"Already existed: {skipped}")
print(f"Failed: {failed}")