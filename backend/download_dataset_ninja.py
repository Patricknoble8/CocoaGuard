from __future__ import annotations

import json
from pathlib import Path

import requests
from dataset_tools.convert import unpack_if_archive
from dataset_tools.repo.download import PATH_DOWNLOAD_URLS
from tqdm import tqdm


DATASET_NAME = "KaraAgro AI Cocoa"
DATASET_SLUG = DATASET_NAME.lower().replace(" ", "-")
CHUNK_SIZE = 1024 * 1024


def main() -> None:
    output_dir = Path("data/dataset-ninja")
    output_dir.mkdir(parents=True, exist_ok=True)

    with open(PATH_DOWNLOAD_URLS, "r", encoding="utf-8") as file:
        datasets = json.load(file)

    download_url = datasets[DATASET_NAME]["download_sly_url"]
    tar_path = output_dir / f"{DATASET_SLUG}.tar"
    existing_size = tar_path.stat().st_size if tar_path.exists() else 0
    headers = {"Range": f"bytes={existing_size}-"} if existing_size else {}

    with requests.get(download_url, stream=True, headers=headers, timeout=120) as response:
        if existing_size and response.status_code != 206:
            print("Server did not resume the partial archive; restarting download.")
            existing_size = 0
            response.close()
            _download_from_start(download_url, tar_path)
            result = unpack_if_archive(str(tar_path))
            print(f"Downloaded and unpacked Dataset Ninja archive to {result}")
            return

        response.raise_for_status()
        content_length = int(response.headers.get("content-length", 0))
        total_size = existing_size + content_length if content_length else None
        mode = "ab" if existing_size else "wb"

        if existing_size:
            print(f"Resuming {tar_path.name} from {existing_size / 1024 / 1024:.1f} MB")

        with tqdm(
            desc=f"Downloading '{DATASET_NAME}'",
            total=total_size,
            initial=existing_size,
            unit="B",
            unit_scale=True,
        ) as progress:
            with tar_path.open(mode) as file:
                for chunk in response.iter_content(CHUNK_SIZE):
                    if not chunk:
                        continue
                    file.write(chunk)
                    progress.update(len(chunk))

    result = unpack_if_archive(str(tar_path))
    print(f"Downloaded and unpacked Dataset Ninja archive to {result}")


def _download_from_start(download_url: str, tar_path: Path) -> None:
    with requests.get(download_url, stream=True, timeout=120) as response:
        response.raise_for_status()
        total_size = int(response.headers.get("content-length", 0))
        with tqdm(
            desc=f"Downloading '{DATASET_NAME}'",
            total=total_size,
            unit="B",
            unit_scale=True,
        ) as progress:
            with tar_path.open("wb") as file:
                for chunk in response.iter_content(CHUNK_SIZE):
                    if not chunk:
                        continue
                    file.write(chunk)
                    progress.update(len(chunk))


if __name__ == "__main__":
    main()
