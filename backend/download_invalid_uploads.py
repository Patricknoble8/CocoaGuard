from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from dataclasses import asdict, dataclass
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from PIL import Image, ImageOps, UnidentifiedImageError


COMMONS_API_URL = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "CocoaGuardAI/1.0 invalid-upload-dataset-builder"
IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
BLOCKED_LICENSE_TERMS = ("fair use", "non-free", "copyrighted free use")
DEFAULT_QUERIES = (
    ("cassava-leaves", "cassava leaf"),
    ("cassava-leaves", "Manihot esculenta leaf"),
    ("maize-leaves", "maize leaf"),
    ("maize-leaves", "corn leaf"),
    ("taro-leaves", "taro leaf"),
    ("taro-leaves", "Colocasia esculenta leaf"),
    ("grape-leaves", "grape leaf"),
    ("hibiscus-leaves", "Hibiscus leaf"),
    ("papaya-leaves", "papaya leaf"),
    ("banana-leaves", "banana leaf"),
    ("mango-leaves", "mango leaf"),
    ("cocoa-pods", "cocoa pod"),
    ("cocoa-pods", "cacao pod"),
    ("cocoa-pods", "Theobroma cacao fruit"),
    ("stems-branches", "plant stem tree branch"),
    ("stems-branches", "cocoa tree trunk"),
    ("farm-wide-photos", "cocoa plantation"),
    ("farm-wide-photos", "agroforestry farm"),
    ("other-plants", "plant leaves close up"),
    ("people-tools", "farmer holding plant"),
    ("screenshots", "mobile phone screenshot"),
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


@dataclass(frozen=True)
class ManifestEntry:
    file: str
    category: str
    query: str
    source: str
    sourceUrl: str
    pageUrl: str
    license: str
    licenseUrl: str
    attribution: str
    width: int
    height: int
    sha256: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Download free-license invalid-upload examples for the "
            "not_cocoa_leaf rejection class."
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/invalid-uploads/public-commons"),
        help="Directory where downloaded invalid-upload images are stored.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help="Manifest JSON path. Defaults to <output-dir>/manifest.json.",
    )
    parser.add_argument(
        "--query",
        action="append",
        default=[],
        help=(
            "Extra query in category=query format, for example "
            "--query cocoa-pods=\"cocoa pod disease\"."
        ),
    )
    parser.add_argument(
        "--no-default-queries",
        action="store_true",
        help="Use only queries provided with --query.",
    )
    parser.add_argument("--max-per-query", type=int, default=20)
    parser.add_argument("--max-side", type=int, default=1024)
    parser.add_argument("--min-width", type=int, default=360)
    parser.add_argument("--min-height", type=int, default=240)
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Delay in seconds between image downloads.",
    )
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "invalid-upload"


def commons_request(params: dict[str, str | int]) -> dict:
    query = urlencode({"format": "json", "formatversion": "2", **params})
    request = Request(
        f"{COMMONS_API_URL}?{query}",
        headers={"User-Agent": USER_AGENT},
    )
    with urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def search_commons(query: str, limit: int, thumb_width: int) -> list[dict]:
    payload = commons_request(
        {
            "action": "query",
            "generator": "search",
            "gsrsearch": query,
            "gsrnamespace": 6,
            "gsrlimit": limit,
            "prop": "imageinfo",
            "iiprop": "url|mime|size|extmetadata",
            "iiurlwidth": thumb_width,
        }
    )
    return payload.get("query", {}).get("pages", [])


def metadata_value(metadata: dict, key: str) -> str:
    value = metadata.get(key, {})
    if isinstance(value, dict):
        raw = value.get("value")
        return str(raw or "")
    return ""


def is_free_license(license_name: str) -> bool:
    normalized = license_name.strip().lower()
    if not normalized:
        return False
    return not any(term in normalized for term in BLOCKED_LICENSE_TERMS)


def load_manifest(path: Path) -> list[dict]:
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


def safe_title(page: dict) -> str:
    return str(page.get("title", "")).encode("utf-8", errors="replace").decode("utf-8")


def download_bytes(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=120) as response:
        return response.read()


def resize_and_encode_jpeg(image_bytes: bytes, max_side: int) -> tuple[bytes, int, int]:
    with Image.open(BytesIO(image_bytes)) as raw_image:
        image = ImageOps.exif_transpose(raw_image).convert("RGB")
        image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        output = BytesIO()
        image.save(output, format="JPEG", quality=90, optimize=True)
        return output.getvalue(), image.width, image.height


def page_url(page: dict) -> str:
    title = str(page.get("title", ""))
    return f"https://commons.wikimedia.org/wiki/{title.replace(' ', '_')}"


def parse_extra_queries(raw_queries: list[str]) -> list[tuple[str, str]]:
    parsed: list[tuple[str, str]] = []
    for raw_query in raw_queries:
        category, separator, query = raw_query.partition("=")
        if not separator or not category.strip() or not query.strip():
            raise SystemExit(
                "Each --query value must use category=query format."
            )
        parsed.append((slugify(category), query.strip()))
    return parsed


def main() -> None:
    args = parse_args()
    if args.max_per_query < 1:
        raise SystemExit("--max-per-query must be at least 1.")

    manifest_path = args.manifest or (args.output_dir / "manifest.json")
    existing_manifest = load_manifest(manifest_path)
    existing_urls = {str(entry.get("sourceUrl")) for entry in existing_manifest}
    entries = [
        ManifestEntry(
            file=str(entry.get("file", "")),
            category=str(entry.get("category", "")),
            query=str(entry.get("query", "")),
            source=str(entry.get("source", "")),
            sourceUrl=str(entry.get("sourceUrl", "")),
            pageUrl=str(entry.get("pageUrl", "")),
            license=str(entry.get("license", "")),
            licenseUrl=str(entry.get("licenseUrl", "")),
            attribution=str(entry.get("attribution", "")),
            width=int(entry.get("width", 0)),
            height=int(entry.get("height", 0)),
            sha256=str(entry.get("sha256", "")),
        )
        for entry in existing_manifest
    ]

    queries = [
        *(() if args.no_default_queries else DEFAULT_QUERIES),
        *parse_extra_queries(args.query),
    ]
    if not queries:
        raise SystemExit("No queries configured. Add --query or omit --no-default-queries.")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    downloaded = 0

    for category, query in queries:
        print(f"Searching Wikimedia Commons: {category} -> {query}")
        try:
            pages = search_commons(query, args.max_per_query * 5, args.max_side)
        except (HTTPError, URLError, TimeoutError) as exc:
            print(f"  skipped query: {exc}")
            continue

        accepted_for_query = 0
        for page in pages:
            if accepted_for_query >= args.max_per_query:
                break

            image_info = (page.get("imageinfo") or [{}])[0]
            mime = str(image_info.get("mime") or "")
            width = int(image_info.get("width") or 0)
            height = int(image_info.get("height") or 0)
            source_url = str(image_info.get("url") or "")
            download_url = str(image_info.get("thumburl") or source_url)
            metadata = image_info.get("extmetadata") or {}
            license_name = metadata_value(metadata, "LicenseShortName")

            if (
                mime not in IMAGE_MIME_TYPES
                or width < args.min_width
                or height < args.min_height
                or not source_url
                or source_url in existing_urls
                or not is_free_license(license_name)
            ):
                continue

            if args.dry_run:
                print(f"  would download: {safe_title(page)} ({license_name})")
                accepted_for_query += 1
                continue

            try:
                time.sleep(max(args.delay, 0.0))
                original_bytes = download_bytes(download_url)
                image_bytes, resized_width, resized_height = resize_and_encode_jpeg(
                    original_bytes,
                    args.max_side,
                )
            except (
                HTTPError,
                URLError,
                TimeoutError,
                UnidentifiedImageError,
                OSError,
            ) as exc:
                print(f"  skipped image: {safe_title(page)} ({exc})")
                continue

            digest = hashlib.sha256(image_bytes).hexdigest()
            filename = f"{slugify(query)}-{digest[:12]}.jpg"
            relative_path = f"{category}/{filename}"
            output_path = args.output_dir / relative_path
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(image_bytes)

            entry = ManifestEntry(
                file=relative_path,
                category=category,
                query=query,
                source="Wikimedia Commons",
                sourceUrl=source_url,
                pageUrl=page_url(page),
                license=license_name,
                licenseUrl=metadata_value(metadata, "LicenseUrl"),
                attribution=metadata_value(metadata, "Attribution"),
                width=resized_width,
                height=resized_height,
                sha256=digest,
            )
            entries.append(entry)
            save_manifest(manifest_path, entries)
            existing_urls.add(source_url)
            accepted_for_query += 1
            downloaded += 1
            print(f"  downloaded: {relative_path}")

    if not args.dry_run:
        save_manifest(manifest_path, entries)
        print(f"Saved manifest to {manifest_path}")
    print(f"Downloaded {downloaded} new image(s).")


if __name__ == "__main__":
    main()
