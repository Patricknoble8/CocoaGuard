#!/usr/bin/env python3
"""Batch-evaluate images against the local CNN model and print CSV results.

Usage:
  python evaluate_model.py --input ./sample_images --output results.csv
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

from app.config import get_settings
from app.model_service import CnnModelService, NonCocoaLeafImageError


def main():
    parser = argparse.ArgumentParser(description="Evaluate images with CNN model")
    parser.add_argument("--input", "-i", required=True, help="Input folder with images")
    parser.add_argument("--output", "-o", default="model_eval.csv", help="Output CSV file")
    args = parser.parse_args()

    input_dir = Path(args.input)
    if not input_dir.exists() or not input_dir.is_dir():
        print("Input must be an existing folder", file=sys.stderr)
        sys.exit(2)

    settings = get_settings()
    svc = CnnModelService(settings)
    try:
        svc.load_model()
    except Exception as exc:
        print(f"Failed to load model: {exc}", file=sys.stderr)
        sys.exit(1)

    rows = []
    for path in sorted(input_dir.iterdir()):
        if not path.is_file():
            continue
        try:
            img_bytes = path.read_bytes()
            try:
                pred = svc.predict(img_bytes)
                rows.append(
                    {
                        "file": str(path.name),
                        "disease": pred.disease_info.diseaseId,
                        "confidence": pred.confidence,
                        "probabilities": json.dumps(pred.probabilities),
                        "error": "",
                    }
                )
            except NonCocoaLeafImageError as exc:
                rows.append(
                    {
                        "file": str(path.name),
                        "disease": "",
                        "confidence": "",
                        "probabilities": "",
                        "error": str(exc),
                    }
                )
        except Exception as exc:
            rows.append(
                {
                    "file": str(path.name),
                    "disease": "",
                    "confidence": "",
                    "probabilities": "",
                    "error": f"read_error: {exc}",
                }
            )

    out_path = Path(args.output)
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["file", "disease", "confidence", "probabilities", "error"]
        )
        writer.writeheader()
        for r in rows:
            writer.writerow(r)

    print(f"Wrote {len(rows)} rows to {out_path}")


if __name__ == "__main__":
    main()
