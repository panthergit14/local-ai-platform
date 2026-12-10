from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image


DEFAULT_ROOT = Path("datasets/training/curated_danbooru_2026")


def verify_image(path: Path) -> tuple[Path, str | None]:
    try:
        with Image.open(path) as image:
            image.verify()
        return path, None
    except Exception as exc:
        return path, str(exc)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate exported training images before sd-scripts training."
    )
    parser.add_argument("root", nargs="?", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument(
        "--quarantine",
        action="store_true",
        help="Move corrupt images and matching .txt sidecars to <root>_corrupt.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    images = sorted(root.glob("*.webp"))
    workers = max(1, int(args.workers))

    print(f"Root:    {root}")
    print(f"Images:  {len(images)}")
    print(f"Workers: {workers}")

    corrupt: list[tuple[Path, str]] = []
    checked = 0

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(verify_image, path) for path in images]
        for future in as_completed(futures):
            path, error = future.result()
            checked += 1
            if error is not None:
                corrupt.append((path, error))
                print(f"CORRUPT: {path.name}: {error}")
            if checked % 10000 == 0:
                print(f"Checked: {checked}/{len(images)} | Corrupt: {len(corrupt)}")

    print(f"Checked: {checked}")
    print(f"Corrupt: {len(corrupt)}")

    if corrupt and args.quarantine:
        destination = root.parent / f"{root.name}_corrupt"
        destination.mkdir(parents=True, exist_ok=True)

        for path, _ in corrupt:
            target = destination / path.name
            path.replace(target)
            sidecar = path.with_suffix(".txt")
            if sidecar.exists():
                sidecar.replace(destination / sidecar.name)
        print(f"Quarantined to: {destination}")

    return 0 if not corrupt else 2


if __name__ == "__main__":
    raise SystemExit(main())
