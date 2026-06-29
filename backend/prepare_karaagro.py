from __future__ import annotations

import argparse
import json
import shutil
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from app.disease_catalog import INVALID_UPLOAD_CLASS_ID, TRAINING_CLASS_ORDER


CLASS_MAP = {
    "cocoa-swollen-shoot-virus-leaf": "cssvd",
    "anthracnose-leaf": "anthracnose",
    "healthy-cocoa-leaf": "healthy",
}

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Convert KaraAgroAI Supervisely annotations into CNN training "
            "folders by cropping labeled cocoa leaf boxes."
        ),
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=Path("data/karaagro-raw"),
        help="Raw KaraAgroAI dataset directory.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/cocoa-leaf"),
        help="Output classification dataset directory.",
    )
    parser.add_argument(
        "--invalid-source-dir",
        action="append",
        default=[],
        type=Path,
        help=(
            "Directory containing invalid upload examples such as cocoa pods, "
            "stems, people, screenshots, other plants, blurry photos, and wide "
            "farm photos. Can be passed more than once."
        ),
    )
    parser.add_argument(
        "--min-size",
        type=int,
        default=48,
        help="Skip bounding boxes smaller than this many pixels on either side.",
    )
    parser.add_argument(
        "--clear",
        action="store_true",
        help="Clear output class folders before writing crops.",
    )
    return parser.parse_args()


def find_annotations(source_dir: Path) -> list[Path]:
    return [
        path
        for path in source_dir.rglob("*.json")
        if path.name.lower() != "meta.json"
    ]


def build_image_index(source_dir: Path) -> dict[str, Path]:
    index: dict[str, Path] = {}
    for path in source_dir.rglob("*"):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            index[path.name] = path
            index[path.stem] = path
    return index


def candidate_image_names(annotation_path: Path, payload: dict[str, Any]) -> list[str]:
    names: list[str] = []
    for key in ("name", "image", "imagePath", "filename"):
        value = payload.get(key)
        if isinstance(value, str) and value:
            names.append(Path(value).name)

    stem = annotation_path.stem
    names.extend([stem, f"{stem}.jpg", f"{stem}.jpeg", f"{stem}.png"])
    if stem.endswith(".jpg") or stem.endswith(".jpeg") or stem.endswith(".png"):
        names.append(stem)
    return names


def find_image(
    annotation_path: Path,
    payload: dict[str, Any],
    image_index: dict[str, Path],
) -> Path | None:
    for name in candidate_image_names(annotation_path, payload):
        if name in image_index:
            return image_index[name]
        stem = Path(name).stem
        if stem in image_index:
            return image_index[stem]
    return None


def object_class_name(obj: dict[str, Any]) -> str | None:
    for key in ("classTitle", "class", "label", "title"):
        value = obj.get(key)
        if isinstance(value, str):
            return value
    return None


def object_bbox(obj: dict[str, Any]) -> tuple[int, int, int, int] | None:
    points = obj.get("points")
    if isinstance(points, dict):
        exterior = points.get("exterior")
        if isinstance(exterior, list) and len(exterior) >= 2:
            xs = [float(point[0]) for point in exterior if len(point) >= 2]
            ys = [float(point[1]) for point in exterior if len(point) >= 2]
            if xs and ys:
                return int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))

    bbox = obj.get("bbox") or obj.get("boundingBox")
    if isinstance(bbox, dict):
        left = bbox.get("left", bbox.get("x"))
        top = bbox.get("top", bbox.get("y"))
        width = bbox.get("width")
        height = bbox.get("height")
        if None not in (left, top, width, height):
            return (
                int(left),
                int(top),
                int(float(left) + float(width)),
                int(float(top) + float(height)),
            )

    return None


def safe_crop(
    image: Image.Image,
    bbox: tuple[int, int, int, int],
    min_size: int,
) -> Image.Image | None:
    left, top, right, bottom = bbox
    width, height = image.size
    left = max(0, min(left, width - 1))
    top = max(0, min(top, height - 1))
    right = max(left + 1, min(right, width))
    bottom = max(top + 1, min(bottom, height))
    if right - left < min_size or bottom - top < min_size:
        return None
    return image.crop((left, top, right, bottom))


def prepare_output(output_dir: Path, clear: bool) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for class_id in TRAINING_CLASS_ORDER:
        class_dir = output_dir / class_id
        if clear and class_dir.exists():
            shutil.rmtree(class_dir)
        class_dir.mkdir(parents=True, exist_ok=True)


def class_from_path(path: Path) -> str | None:
    normalized_parts = [part.lower() for part in path.parts]
    normalized_name = path.name.lower()
    for raw_class, class_id in CLASS_MAP.items():
        if raw_class in normalized_parts or normalized_name.startswith(raw_class):
            return class_id
    for class_id in CLASS_MAP.values():
        if class_id in normalized_parts or normalized_name.startswith(class_id):
            return class_id
    return None


def prepare_zip_archives(source_dir: Path, output_dir: Path) -> Counter[str]:
    counts: Counter[str] = Counter()
    for archive_path in source_dir.rglob("*.zip"):
        class_id = class_from_path(archive_path)
        if class_id is None:
            continue

        with zipfile.ZipFile(archive_path) as archive:
            for member in archive.infolist():
                member_path = Path(member.filename)
                if member.is_dir() or member_path.suffix.lower() not in IMAGE_EXTENSIONS:
                    continue

                output_name = f"{archive_path.stem}_{counts[class_id]:06d}{member_path.suffix.lower()}"
                with archive.open(member) as source, (output_dir / class_id / output_name).open("wb") as target:
                    shutil.copyfileobj(source, target)
                counts[class_id] += 1
    return counts


def prepare_loose_class_images(source_dir: Path, output_dir: Path) -> Counter[str]:
    counts: Counter[str] = Counter()
    output_root = output_dir.resolve()
    for image_path in source_dir.rglob("*"):
        if not image_path.is_file() or image_path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        if output_root in image_path.resolve().parents:
            continue
        class_id = class_from_path(image_path)
        if class_id is None:
            continue
        output_name = f"{image_path.stem}_{counts[class_id]:06d}{image_path.suffix.lower()}"
        shutil.copy2(image_path, output_dir / class_id / output_name)
        counts[class_id] += 1
    return counts


def prepare_invalid_upload_images(
    source_dirs: list[Path],
    output_dir: Path,
) -> Counter[str]:
    counts: Counter[str] = Counter()
    output_root = output_dir.resolve()

    for source_dir in source_dirs:
        if not source_dir.exists():
            raise SystemExit(f"Invalid upload source directory not found: {source_dir}")

        for image_path in source_dir.rglob("*"):
            if not image_path.is_file() or image_path.suffix.lower() not in IMAGE_EXTENSIONS:
                continue
            if output_root in image_path.resolve().parents:
                continue

            output_name = (
                f"{image_path.stem}_{counts[INVALID_UPLOAD_CLASS_ID]:06d}"
                f"{image_path.suffix.lower()}"
            )
            shutil.copy2(
                image_path,
                output_dir / INVALID_UPLOAD_CLASS_ID / output_name,
            )
            counts[INVALID_UPLOAD_CLASS_ID] += 1

    return counts


def main() -> None:
    args = parse_args()
    if not args.source_dir.exists():
        raise SystemExit(f"Source directory not found: {args.source_dir}")

    prepare_output(args.output_dir, args.clear)
    image_index = build_image_index(args.source_dir)
    annotation_paths = find_annotations(args.source_dir)
    counts = prepare_zip_archives(args.source_dir, args.output_dir)
    counts.update(prepare_loose_class_images(args.source_dir, args.output_dir))
    counts.update(
        prepare_invalid_upload_images(args.invalid_source_dir, args.output_dir)
    )
    skipped: Counter[str] = Counter()

    for annotation_path in annotation_paths:
        try:
            payload = json.loads(annotation_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            skipped["invalid_json"] += 1
            continue

        image_path = find_image(annotation_path, payload, image_index)
        if image_path is None:
            skipped["missing_image"] += 1
            continue

        objects = payload.get("objects")
        if not isinstance(objects, list):
            skipped["missing_objects"] += 1
            continue

        with Image.open(image_path) as raw_image:
            image = ImageOps.exif_transpose(raw_image).convert("RGB")
            for index, obj in enumerate(objects):
                if not isinstance(obj, dict):
                    continue

                raw_class = object_class_name(obj)
                class_id = CLASS_MAP.get(raw_class or "")
                if class_id is None:
                    continue

                bbox = object_bbox(obj)
                if bbox is None:
                    skipped["missing_bbox"] += 1
                    continue

                crop = safe_crop(image, bbox, args.min_size)
                if crop is None:
                    skipped["small_crop"] += 1
                    continue

                output_name = f"{image_path.stem}_{index:03d}.jpg"
                crop.save(args.output_dir / class_id / output_name, quality=92)
                counts[class_id] += 1

    print("Prepared KaraAgroAI CNN dataset")
    for class_id in TRAINING_CLASS_ORDER:
        print(f"  {class_id}: {counts[class_id]} crops")
    if counts[INVALID_UPLOAD_CLASS_ID] == 0:
        print(
            "  warning: not_cocoa_leaf has no images. Add invalid examples with "
            "--invalid-source-dir before training the 4-class model."
        )
    if skipped:
        print("Skipped")
        for reason, count in skipped.items():
            print(f"  {reason}: {count}")


if __name__ == "__main__":
    main()
