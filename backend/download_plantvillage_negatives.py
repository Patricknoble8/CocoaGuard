from __future__ import annotations

import argparse
import hashlib
import json
import random
import time
from dataclasses import asdict, dataclass
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from PIL import Image, ImageOps, UnidentifiedImageError


REPOSITORY = "spMohanty/PlantVillage-Dataset"
REVISION = "7f7ecc7e1eaca78107e3affe7cb5abd9427e139a"
API_ROOT = f"https://api.github.com/repos/{REPOSITORY}/contents/raw/color"
USER_AGENT = "CocoaGuardAI/1.0 non-cocoa-dataset-builder"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
DEFAULT_CLASS_DIRECTORIES = (
    "Apple___healthy",
    "Corn_(maize)___healthy",
    "Grape___healthy",
    "Pepper,_bell___healthy",
    "Potato___healthy",
    "Strawberry___healthy",
    "Tomato___healthy",
)


@dataclass(frozen=True)
class ManifestEntry:
    file: str
    plant_class: str
    source: str
    source_url: str
    repository: str
    revision: str
    width: int
    height: int
    sha256: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download PlantVillage crop leaves for CocoaGuard's rejection class.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/invalid-uploads/plantvillage"),
    )
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument(
        "--class-directory",
        action="append",
        default=[],
        help="PlantVillage raw/color directory. Repeat to replace the defaults.",
    )
    parser.add_argument("--max-per-class", type=int, default=90)
    parser.add_argument("--max-side", type=int, default=1024)
    parser.add_argument("--delay", type=float, default=0.05)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--seed", type=int, default=1337)
    return parser.parse_args()


def request_json(url: str, timeout: int) -> object:
    request = Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": USER_AGENT,
        },
    )
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def download_bytes(url: str, timeout: int) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        return response.read()


def class_directory_url(class_directory: str) -> str:
    return f"{API_ROOT}/{quote(class_directory, safe='')}?ref={REVISION}"


def list_image_entries(class_directory: str, timeout: int) -> list[dict[str, str]]:
    payload = request_json(class_directory_url(class_directory), timeout)
    if not isinstance(payload, list):
        raise ValueError(f"Unexpected GitHub response for {class_directory}.")

    entries: list[dict[str, str]] = []
    for item in payload:
        if not isinstance(item, dict) or item.get("type") != "file":
            continue
        download_url = item.get("download_url")
        name = str(item.get("name") or "")
        if (
            not isinstance(download_url, str)
            or Path(name).suffix.lower() not in IMAGE_EXTENSIONS
        ):
            continue
        entries.append({"name": name, "download_url": download_url})
    return entries


def load_manifest(path: Path) -> list[dict[str, object]]:
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return payload if isinstance(payload, list) else []


def save_manifest(path: Path, entries: list[ManifestEntry]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps([asdict(entry) for entry in entries], indent=2),
        encoding="utf-8",
    )


def normalize_to_jpeg(image_bytes: bytes, max_side: int) -> tuple[bytes, int, int]:
    with Image.open(BytesIO(image_bytes)) as raw_image:
        image = ImageOps.exif_transpose(raw_image).convert("RGB")
        image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        output = BytesIO()
        image.save(output, format="JPEG", quality=90, optimize=True)
        return output.getvalue(), image.width, image.height


def existing_entries(path: Path) -> tuple[list[ManifestEntry], set[str], set[str]]:
    entries: list[ManifestEntry] = []
    source_urls: set[str] = set()
    hashes: set[str] = set()
    for raw_entry in load_manifest(path):
        try:
            entry = ManifestEntry(
                file=str(raw_entry["file"]),
                plant_class=str(raw_entry["plant_class"]),
                source=str(raw_entry["source"]),
                source_url=str(raw_entry["source_url"]),
                repository=str(raw_entry["repository"]),
                revision=str(raw_entry["revision"]),
                width=int(raw_entry["width"]),
                height=int(raw_entry["height"]),
                sha256=str(raw_entry["sha256"]),
            )
        except (KeyError, TypeError, ValueError):
            continue
        entries.append(entry)
        source_urls.add(entry.source_url)
        hashes.add(entry.sha256)
    return entries, source_urls, hashes


def main() -> None:
    args = parse_args()
    if args.max_per_class < 1:
        raise SystemExit("--max-per-class must be at least 1.")
    if args.max_side < 32:
        raise SystemExit("--max-side must be at least 32.")
    if args.timeout < 1:
        raise SystemExit("--timeout must be at least 1 second.")

    output_dir = args.output_dir
    manifest_path = args.manifest or (output_dir / "manifest.json")
    output_dir.mkdir(parents=True, exist_ok=True)
    entries, source_urls, hashes = existing_entries(manifest_path)
    class_directories = tuple(args.class_directory or DEFAULT_CLASS_DIRECTORIES)
    rng = random.Random(args.seed)
    downloaded = 0

    for class_directory in class_directories:
        print(f"Listing PlantVillage: {class_directory}")
        try:
            candidates = list_image_entries(class_directory, args.timeout)
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            print(f"  skipped class: {exc}")
            continue

        rng.shuffle(candidates)
        accepted = 0
        for candidate in candidates:
            if accepted >= args.max_per_class:
                break
            source_url = candidate["download_url"]
            if source_url in source_urls:
                continue
            try:
                time.sleep(max(args.delay, 0.0))
                image_bytes, width, height = normalize_to_jpeg(
                    download_bytes(source_url, args.timeout),
                    args.max_side,
                )
            except (HTTPError, URLError, TimeoutError, UnidentifiedImageError, OSError) as exc:
                print(f"  skipped image: {candidate['name']} ({exc})")
                continue

            digest = hashlib.sha256(image_bytes).hexdigest()
            if digest in hashes:
                source_urls.add(source_url)
                continue

            relative_path = Path(class_directory) / f"{digest[:16]}.jpg"
            target_path = output_dir / relative_path
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_bytes(image_bytes)
            entries.append(
                ManifestEntry(
                    file=relative_path.as_posix(),
                    plant_class=class_directory,
                    source="PlantVillage Dataset",
                    source_url=source_url,
                    repository=REPOSITORY,
                    revision=REVISION,
                    width=width,
                    height=height,
                    sha256=digest,
                )
            )
            source_urls.add(source_url)
            hashes.add(digest)
            downloaded += 1
            accepted += 1

        print(f"  downloaded {accepted} image(s)")

    save_manifest(manifest_path, entries)
    print(f"Saved manifest to {manifest_path}")
    print(f"Downloaded {downloaded} new image(s).")


if __name__ == "__main__":
    main()
