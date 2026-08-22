from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
PROVENANCE_FILE_NAME = "provenance.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Import reviewed invalid uploads into the CNN rejection class.",
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        action="append",
        required=True,
        help="Directory containing reviewed non-cocoa images. Repeat as needed.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/cocoa-leaf/not_cocoa_leaf"),
    )
    return parser.parse_args()


def image_paths(source_dir: Path) -> list[Path]:
    return sorted(
        path
        for path in source_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def provenance_path(output_dir: Path) -> Path:
    return output_dir / PROVENANCE_FILE_NAME


def load_provenance(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    images = payload.get("images") if isinstance(payload, dict) else None
    return images if isinstance(images, dict) else {}


def source_tags(source_path: Path) -> set[str]:
    normalized = str(source_path).lower()
    return {"cassava"} if "cassava" in normalized or "manioc" in normalized else set()


def save_provenance(path: Path, images: dict[str, dict]) -> None:
    path.write_text(
        json.dumps({"version": 1, "images": images}, indent=2, sort_keys=True),
        encoding="utf-8",
    )


def main() -> None:
    args = parse_args()
    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    output_root = output_dir.resolve()
    existing_paths_by_hash = {sha256(path): path for path in image_paths(output_dir)}
    provenance_file = provenance_path(output_dir)
    provenance = load_provenance(provenance_file)
    imported = 0
    duplicates = 0

    for source_dir in args.source_dir:
        if not source_dir.exists():
            raise SystemExit(f"Source directory not found: {source_dir}")
        for source_path in image_paths(source_dir):
            if output_root in source_path.resolve().parents:
                continue
            digest = sha256(source_path)
            target_path = existing_paths_by_hash.get(digest)
            if target_path:
                duplicates += 1
            else:
                target_path = output_dir / f"non_cocoa_{digest[:20]}{source_path.suffix.lower()}"
                shutil.copy2(source_path, target_path)
                existing_paths_by_hash[digest] = target_path
                imported += 1

            relative_target = str(target_path.relative_to(output_dir))
            record = provenance.setdefault(
                relative_target,
                {"sha256": digest, "sources": [], "tags": []},
            )
            record["sources"] = sorted({*record.get("sources", []), str(source_path)})
            record["tags"] = sorted(set(record.get("tags", [])) | source_tags(source_path))

    save_provenance(provenance_file, provenance)

    print(f"Imported {imported} image(s); skipped {duplicates} duplicate(s).")


if __name__ == "__main__":
    main()
