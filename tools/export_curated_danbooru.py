from __future__ import annotations

import argparse
import io
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pyarrow.parquet as pq
from PIL import Image

try:
    from pillow_heif import register_avif_opener
except ImportError:
    register_avif_opener = None


DEFAULT_SOURCE = Path("datasets/hf/curated-danbooru-2026")
DEFAULT_OUTPUT = Path("datasets/training/curated_danbooru_2026")


def format_duration(seconds: float | None) -> str:
    if seconds is None or seconds < 0:
        return "--:--:--"
    seconds = int(seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _valid_image(path: Path) -> bool:
    if not path.exists():
        return False
    try:
        with Image.open(path) as image:
            image.verify()
        return True
    except Exception:
        return False


def export_one(
    image_bytes: bytes,
    prompt: object,
    booru_id: object,
    output: Path,
    quality: int,
    method: int,
) -> tuple[str, str | None]:
    stem = str(booru_id)
    image_path = output / f"{stem}.webp"
    caption_path = output / f"{stem}.txt"

    image_valid = _valid_image(image_path)
    caption_exists = caption_path.exists()

    if image_valid and caption_exists:
        return "skipped", None

    temp_image = image_path.with_suffix(".webp.tmp")
    temp_caption = caption_path.with_suffix(".txt.tmp")

    try:
        if not image_valid:
            if image_path.exists():
                image_path.unlink()
            if temp_image.exists():
                temp_image.unlink()

            with Image.open(io.BytesIO(image_bytes)) as source:
                converted = source.convert("RGB")
                converted.save(
                    temp_image,
                    "WEBP",
                    quality=quality,
                    method=method,
                )

            if not _valid_image(temp_image):
                raise RuntimeError("exported WebP failed verification")
            temp_image.replace(image_path)

        if not caption_exists:
            if temp_caption.exists():
                temp_caption.unlink()
            temp_caption.write_text(
                "" if prompt is None else str(prompt),
                encoding="utf-8",
            )
            temp_caption.replace(caption_path)

        return "exported", None
    except Exception as exc:
        for temp in (temp_image, temp_caption):
            try:
                if temp.exists():
                    temp.unlink()
            except OSError:
                pass
        return "failed", f"id={stem} error={exc}"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Export aipracticecafe/curated-danbooru-2026 Parquet shards "
            "to WebP images and .txt captions."
        )
    )
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--batch-size", type=int, default=256)
    parser.add_argument("--quality", type=int, default=95)
    parser.add_argument("--method", type=int, default=0)
    parser.add_argument(
        "--progress-every",
        type=int,
        default=1000,
        help="Print progress after this many completed rows.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if register_avif_opener is not None:
        register_avif_opener()

    workers = max(1, args.workers)
    batch_size = max(1, args.batch_size)
    quality = max(0, min(100, args.quality))
    method = max(0, min(6, args.method))
    progress_every = max(1, args.progress_every)

    source = args.source.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)

    parquet_files = sorted(source.glob("*.parquet"))
    if not parquet_files:
        print(f"No Parquet files found under: {source}")
        return 1

    total_rows = sum(
        pq.ParquetFile(path).metadata.num_rows
        for path in parquet_files
    )

    print(f"Source:       {source}")
    print(f"Output:       {output}")
    print(f"Shards:       {len(parquet_files)}")
    print(f"Rows:         {total_rows}")
    print(f"Workers:      {workers}")
    print(f"Batch size:   {batch_size}")
    print(f"WebP quality: {quality}")
    print(f"WebP method:  {method}")
    print(f"CPU threads:  {os.cpu_count() or 'unknown'}")
    print()

    scanned = 0
    exported = 0
    skipped = 0
    failed = 0
    started = time.perf_counter()
    first_export_time: float | None = None
    failures: list[str] = []

    def print_progress() -> None:
        elapsed = time.perf_counter() - started
        export_elapsed = (
            time.perf_counter() - first_export_time
            if first_export_time is not None
            else 0.0
        )
        speed = exported / export_elapsed if export_elapsed > 0 else 0.0
        remaining = max(0, total_rows - scanned)
        eta = remaining / speed if speed > 0 else None
        percent = (scanned / total_rows * 100.0) if total_rows else 100.0

        print(
            f"Progress: {scanned}/{total_rows} ({percent:.2f}%) | "
            f"New: {exported} | Skipped: {skipped} | Failed: {failed} | "
            f"Speed: {speed:.2f} img/s | "
            f"Elapsed: {format_duration(elapsed)} | "
            f"ETA: {format_duration(eta)}"
        )

    with ThreadPoolExecutor(max_workers=workers) as executor:
        for shard_index, parquet_path in enumerate(parquet_files, 1):
            print(
                f"[{shard_index}/{len(parquet_files)}] "
                f"Reading: {parquet_path.name}"
            )

            parquet = pq.ParquetFile(parquet_path)

            for batch in parquet.iter_batches(
                batch_size=batch_size,
                columns=["image", "prompt", "booru_id"],
                use_threads=True,
            ):
                table = batch.to_pydict()

                futures = [
                    executor.submit(
                        export_one,
                        image_bytes,
                        prompt,
                        booru_id,
                        output,
                        quality,
                        method,
                    )
                    for image_bytes, prompt, booru_id in zip(
                        table["image"],
                        table["prompt"],
                        table["booru_id"],
                    )
                ]

                for future in as_completed(futures):
                    status, error = future.result()
                    scanned += 1

                    if status == "exported":
                        if first_export_time is None:
                            first_export_time = time.perf_counter()
                        exported += 1
                    elif status == "skipped":
                        skipped += 1
                    else:
                        failed += 1
                        if error:
                            failures.append(
                                f"{parquet_path.name}: {error}"
                            )
                            print(
                                f"FAILED: {parquet_path.name}: {error}"
                            )

                    if scanned % progress_every == 0:
                        print_progress()

    print()
    print_progress()
    print()
    print("Done")
    print(f"Newly exported: {exported}")
    print(f"Already existed: {skipped}")
    print(f"Failed: {failed}")

    if failures:
        print("\nFirst failures:")
        for failure in failures[:20]:
            print(f"- {failure}")

    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
