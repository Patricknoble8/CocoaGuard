from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


DATASET_API_URL = (
    "https://dataverse.harvard.edu/api/datasets/:persistentId"
    "?persistentId=doi:10.7910/DVN/BBGQSP"
)
DATAFILE_URL = "https://dataverse.harvard.edu/api/access/datafile/{file_id}"
CLASS_PREFIXES = ("anthracnose", "cssvd", "healthy")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download KaraAgroAI Cocoa archives from Harvard Dataverse.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/karaagro-raw"),
        help="Destination directory for downloaded archives.",
    )
    parser.add_argument(
        "--api-token",
        default=os.environ.get("DATAVERSE_API_TOKEN"),
        help="Optional Harvard Dataverse API token for restricted files.",
    )
    parser.add_argument(
        "--include-rar",
        action="store_true",
        help="Also download RAR archives. ZIP files are enough for the default workflow.",
    )
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help="Download accessible archives even if not every class is available.",
    )
    return parser.parse_args()


def request_json(url: str, api_token: str | None = None) -> dict:
    headers = {"User-Agent": "CocoaGuardAI/1.0 dataset downloader"}
    if api_token:
        headers["X-Dataverse-key"] = api_token
    request = Request(url, headers=headers)
    with urlopen(request, timeout=120) as response:
        return json.loads(response.read().decode("utf-8"))


def dataset_files(api_token: str | None) -> list[dict]:
    payload = request_json(DATASET_API_URL, api_token)
    return payload["data"]["latestVersion"]["files"]


def wanted_file(file_item: dict, include_rar: bool) -> bool:
    label = file_item["label"].lower()
    if not label.startswith(CLASS_PREFIXES):
        return False
    if label.endswith(".zip"):
        return True
    return include_rar and label.endswith(".rar")


def class_from_label(label: str) -> str | None:
    lower_label = label.lower()
    for prefix in CLASS_PREFIXES:
        if lower_label.startswith(prefix):
            return prefix
    return None


def download_file(
    *,
    file_id: int,
    label: str,
    output_path: Path,
    api_token: str | None,
    expected_size: int | None,
) -> None:
    headers = {"User-Agent": "CocoaGuardAI/1.0 dataset downloader"}
    if api_token:
        headers["X-Dataverse-key"] = api_token

    existing_size = output_path.stat().st_size if output_path.exists() else 0
    if expected_size and existing_size >= expected_size:
        print(f"Already downloaded: {label}")
        return
    if existing_size > 0:
        headers["Range"] = f"bytes={existing_size}-"
        print(f"Resuming {label} from {existing_size / 1024 / 1024:.1f} MB")

    request = Request(DATAFILE_URL.format(file_id=file_id), headers=headers)
    with urlopen(request, timeout=120) as response:
        status_code = getattr(response, "status", None)
        resume_supported = existing_size > 0 and status_code == 206
        if existing_size > 0 and not resume_supported:
            print(f"{label}: server did not resume; restarting the archive.")
            existing_size = 0

        total = response.headers.get("Content-Length")
        expected = expected_size or (int(total) if total and total.isdigit() else None)
        bytes_written = existing_size
        mode = "ab" if resume_supported else "wb"
        with output_path.open(mode) as file:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                file.write(chunk)
                bytes_written += len(chunk)
                if expected:
                    percent = (bytes_written / expected) * 100
                    print(f"\r{label}: {percent:5.1f}%", end="")
        print()

    if expected_size and output_path.stat().st_size != expected_size:
        raise RuntimeError(
            f"{label} is incomplete. Expected {expected_size} bytes, got "
            f"{output_path.stat().st_size} bytes. Rerun the downloader to resume."
        )

    if output_path.stat().st_size < 1024 * 1024:
        preview = output_path.read_text(
            encoding="utf-8",
            errors="ignore",
        )[:200]
        raise RuntimeError(
            f"{label} did not download as an archive. Response begins: {preview!r}"
        )


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    files = [item for item in dataset_files(args.api_token) if wanted_file(item, args.include_rar)]
    if not files:
        raise SystemExit("No KaraAgroAI archive files found in Dataverse metadata.")

    accessible_classes = {
        class_id
        for item in files
        if args.api_token or not item.get("restricted")
        for class_id in [class_from_label(item["label"])]
        if class_id
    }
    missing_classes = sorted(set(CLASS_PREFIXES) - accessible_classes)
    if missing_classes and not args.allow_partial:
        raise SystemExit(
            "KaraAgroAI archives are not accessible for every model class. "
            f"Missing: {', '.join(missing_classes)}. "
            "Set DATAVERSE_API_TOKEN after access is granted, or rerun with "
            "--allow-partial for inspection only."
        )

    skipped: list[str] = []
    downloaded = 0

    for item in files:
        data_file = item["dataFile"]
        label = item["label"]
        output_path = args.output_dir / label

        if output_path.exists() and output_path.stat().st_size == data_file["filesize"]:
            print(f"Already downloaded: {label}")
            downloaded += 1
            continue

        if item.get("restricted") and not args.api_token:
            skipped.append(label)
            continue

        print(f"Downloading {label} ({data_file['filesize'] / 1024 / 1024:.1f} MB)")
        try:
            download_file(
                file_id=data_file["id"],
                label=label,
                output_path=output_path,
                api_token=args.api_token,
                expected_size=data_file["filesize"],
            )
            downloaded += 1
        except HTTPError as exc:
            if exc.code in (401, 403):
                skipped.append(label)
                continue
            raise

    if skipped:
        print("Skipped restricted or inaccessible files:")
        for label in skipped:
            print(f"  {label}")

    if downloaded == 0:
        raise SystemExit(
            "No class archives were downloaded. KaraAgroAI disease archives are "
            "currently restricted; set DATAVERSE_API_TOKEN after access is granted."
        )

    print(f"Downloaded {downloaded} KaraAgroAI archive(s) to {args.output_dir}")


if __name__ == "__main__":
    main()
