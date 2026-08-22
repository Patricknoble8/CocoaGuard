from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import random
import struct
import time
import zlib
from dataclasses import asdict, dataclass
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from PIL import Image, ImageOps, UnidentifiedImageError


DATASET_URL = (
    "https://www.kaggle.com/api/v1/datasets/download/"
    "visalakshiiyer/cassava-image-dataset"
)
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
EOCD_SIGNATURE = b"PK\x05\x06"
CENTRAL_DIRECTORY_SIGNATURE = b"PK\x01\x02"
LOCAL_FILE_SIGNATURE = b"PK\x03\x04"


@dataclass(frozen=True)
class ZipEntry:
    name: str
    compressed_size: int
    uncompressed_size: int
    compression: int
    local_header_offset: int


@dataclass(frozen=True)
class ManifestEntry:
    file: str
    archive_entry: str
    source: str
    source_url: str
    license: str
    width: int
    height: int
    sha256: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Download a selected sample of farm-captured cassava images from "
            "a public Kaggle ZIP without downloading the full archive."
        ),
    )
    parser.add_argument("--url", default=DATASET_URL)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/invalid-uploads/kaggle-cassava"),
    )
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--max-images", type=int, default=300)
    parser.add_argument("--max-side", type=int, default=1024)
    parser.add_argument("--seed", type=int, default=1337)
    parser.add_argument("--tail-bytes", type=int, default=128 * 1024)
    parser.add_argument("--workers", type=int, default=4)
    return parser.parse_args()


def fetch_range(url: str, range_value: str) -> tuple[bytes, str, str]:
    for attempt in range(3):
        request = Request(
            url,
            headers={
                "Range": f"bytes={range_value}",
                "User-Agent": "CocoaGuardAI/1.0 cassava-negative-builder",
            },
        )
        try:
            with urlopen(request, timeout=45) as response:
                return (
                    response.read(),
                    str(response.headers.get("Content-Range", "")),
                    response.geturl(),
                )
        except (HTTPError, URLError, OSError):
            if attempt == 2:
                raise
            time.sleep(1 + attempt)
    raise RuntimeError("Unreachable range request retry state.")


def content_range_start(content_range: str) -> int:
    try:
        unit, value = content_range.split(" ", 1)
        byte_range, _ = value.split("/", 1)
        start, _ = byte_range.split("-", 1)
    except ValueError as exc:
        raise ValueError("Remote server did not return a byte Content-Range.") from exc
    if unit != "bytes":
        raise ValueError("Remote server did not return a byte Content-Range.")
    return int(start)


def parse_central_directory(payload: bytes) -> tuple[int, int]:
    eocd_index = payload.rfind(EOCD_SIGNATURE)
    if eocd_index < 0 or eocd_index + 22 > len(payload):
        raise ValueError("Could not find the ZIP end-of-central-directory record.")
    fields = struct.unpack_from("<4s4H2LH", payload, eocd_index)
    _, disk, central_disk, entries_on_disk, entries, size, offset, _ = fields
    if disk or central_disk or entries_on_disk != entries:
        raise ValueError("Multi-disk ZIP archives are not supported.")
    if size == 0xFFFFFFFF or offset == 0xFFFFFFFF:
        raise ValueError("ZIP64 archives are not supported by this downloader.")
    return int(offset), int(size)


def parse_zip_entries(payload: bytes) -> list[ZipEntry]:
    entries: list[ZipEntry] = []
    index = 0
    while index < len(payload):
        if payload[index : index + 4] != CENTRAL_DIRECTORY_SIGNATURE:
            raise ValueError("Malformed ZIP central directory.")
        if index + 46 > len(payload):
            raise ValueError("Truncated ZIP central directory.")
        fields = struct.unpack_from("<4s6H3L5H2L", payload, index)
        _, _, _, flags, compression, _, _, _, compressed_size, uncompressed_size, name_size, extra_size, comment_size, _, _, _, local_header_offset = fields
        name_start = index + 46
        name_end = name_start + name_size
        if name_end > len(payload):
            raise ValueError("Truncated ZIP filename.")
        encoding = "utf-8" if flags & 0x800 else "cp437"
        name = payload[name_start:name_end].decode(encoding, errors="replace")
        entries.append(
            ZipEntry(
                name=name,
                compressed_size=int(compressed_size),
                uncompressed_size=int(uncompressed_size),
                compression=int(compression),
                local_header_offset=int(local_header_offset),
            ),
        )
        index = name_end + extra_size + comment_size
    return entries


def load_zip_entries(url: str, tail_bytes: int) -> tuple[list[ZipEntry], str]:
    tail, content_range, resolved_url = fetch_range(url, f"-{tail_bytes}")
    tail_start = content_range_start(content_range)
    central_offset, central_size = parse_central_directory(tail)
    central_end = central_offset + central_size
    if central_offset >= tail_start and central_end <= tail_start + len(tail):
        central = tail[central_offset - tail_start : central_end - tail_start]
    else:
        central, _, _ = fetch_range(
            resolved_url,
            f"{central_offset}-{central_end - 1}",
        )
    return parse_zip_entries(central), resolved_url


def read_zip_entry(url: str, entry: ZipEntry) -> bytes:
    local_header, _, _ = fetch_range(
        url,
        f"{entry.local_header_offset}-{entry.local_header_offset + 4095}",
    )
    if local_header[:4] != LOCAL_FILE_SIGNATURE or len(local_header) < 30:
        raise ValueError(f"Invalid local ZIP header for {entry.name}.")
    _, _, _, _, _, _, _, _, _, name_size, extra_size = struct.unpack_from(
        "<4s5H3L2H",
        local_header,
    )
    data_start = entry.local_header_offset + 30 + name_size + extra_size
    compressed, _, _ = fetch_range(
        url,
        f"{data_start}-{data_start + entry.compressed_size - 1}",
    )
    if len(compressed) != entry.compressed_size:
        raise ValueError(f"Incomplete ZIP entry download for {entry.name}.")
    if entry.compression == 0:
        return compressed
    if entry.compression == 8:
        return zlib.decompress(compressed, -zlib.MAX_WBITS)
    raise ValueError(
        f"Unsupported ZIP compression method {entry.compression} for {entry.name}.",
    )


def normalize_image(image_bytes: bytes, max_side: int) -> tuple[bytes, int, int]:
    with Image.open(BytesIO(image_bytes)) as raw_image:
        image = ImageOps.exif_transpose(raw_image).convert("RGB")
        image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        output = BytesIO()
        image.save(output, format="JPEG", quality=90, optimize=True)
        return output.getvalue(), image.width, image.height


def image_entries(entries: list[ZipEntry]) -> list[ZipEntry]:
    return [
        entry
        for entry in entries
        if Path(entry.name).suffix.lower() in IMAGE_EXTENSIONS
        and entry.compressed_size > 0
        and entry.uncompressed_size > 0
    ]


def main() -> None:
    args = parse_args()
    if (
        args.max_images < 1
        or args.max_side < 64
        or args.tail_bytes < 1024
        or args.workers < 1
    ):
        raise SystemExit("--max-images, --max-side, --tail-bytes, or --workers is too small.")

    raw_entries, resolved_url = load_zip_entries(args.url, args.tail_bytes)
    entries = image_entries(raw_entries)
    if not entries:
        raise SystemExit("The remote archive did not contain image files.")
    selected = random.Random(args.seed).sample(entries, min(args.max_images, len(entries)))
    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = args.manifest or output_dir / "manifest.json"
    manifest: list[ManifestEntry] = []

    def download_entry(entry: ZipEntry) -> ManifestEntry:
        image_bytes = read_zip_entry(resolved_url, entry)
        normalized, width, height = normalize_image(image_bytes, args.max_side)
        digest = hashlib.sha256(normalized).hexdigest()
        filename = f"cassava_{digest[:20]}.jpg"
        (output_dir / filename).write_bytes(normalized)
        return ManifestEntry(
            file=filename,
            archive_entry=entry.name,
            source="Kaggle Cassava Image Dataset",
            source_url=args.url,
            license="CC0: Public Domain",
            width=width,
            height=height,
            sha256=digest,
        )

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {executor.submit(download_entry, entry): entry for entry in selected}
        for index, future in enumerate(as_completed(futures), start=1):
            entry = futures[future]
            try:
                downloaded = future.result()
            except (OSError, UnidentifiedImageError, ValueError, zlib.error) as exc:
                print(f"Skipped {entry.name}: {exc}", flush=True)
                continue
            manifest.append(downloaded)
            print(f"Downloaded {index}/{len(selected)}: {entry.name}", flush=True)

    manifest_path.write_text(
        json.dumps([asdict(entry) for entry in manifest], indent=2),
        encoding="utf-8",
    )
    print(f"Saved {len(manifest)} cassava images to {output_dir}")


if __name__ == "__main__":
    main()
