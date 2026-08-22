from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


ABLATIONS = (
    {
        "key": "full-model",
        "name": "Full Model",
        "metrics": Path("models/cnn-cocoa-leaf-v1.metrics.json"),
        "command": None,
        "observation": "Best performance",
    },
    {
        "key": "without-class-weights",
        "name": "Without Class Weights",
        "metrics": Path("models/ablations/cnn-without-class-weights.metrics.json"),
        "output": Path("models/ablations/cnn-without-class-weights.keras"),
        "command": [
            "--disable-class-weights",
            "--allow-unready-training",
        ],
        "observation": "Reduced minority class performance",
    },
    {
        "key": "without-image-augmentation",
        "name": "Without Image Augmentation",
        "metrics": Path("models/ablations/cnn-without-image-augmentation.metrics.json"),
        "output": Path("models/ablations/cnn-without-image-augmentation.keras"),
        "command": [
            "--disable-image-augmentation",
            "--allow-unready-training",
        ],
        "observation": "Increased overfitting",
    },
    {
        "key": "without-rejection-class",
        "name": "Without Rejection Class",
        "metrics": Path("models/ablations/cnn-without-rejection-class.metrics.json"),
        "output": Path("models/ablations/cnn-without-rejection-class.keras"),
        "command": [
            "--exclude-rejection-class",
            "--allow-unready-training",
        ],
        "observation": "Higher closed-set accuracy but unsafe deployment",
    },
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run CocoaGuard CNN ablation study experiments.",
    )
    parser.add_argument("--data-dir", type=Path, default=Path("data/cocoa-leaf"))
    parser.add_argument("--epochs", type=int, default=25)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--image-size", type=int, default=224)
    parser.add_argument("--seed", type=int, default=1337)
    parser.add_argument(
        "--max-images-per-class",
        type=int,
        default=None,
        help="Optional cap for smoke tests; omit for the real ablation study.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("models/ablations/ablation-study.json"),
        help="Combined ablation summary JSON.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Rerun ablations even if their metrics already exist.",
    )
    return parser.parse_args()


def run_ablation(ablation: dict[str, object], args: argparse.Namespace) -> None:
    metrics_path = Path(ablation["metrics"])
    if metrics_path.exists() and not args.force:
        print(f"Skipping {ablation['name']}; metrics already exist at {metrics_path}")
        return

    command_args = ablation["command"]
    if command_args is None:
        return

    output_path = Path(ablation["output"])
    matrix_path = output_path.with_suffix(".confusion-matrix.csv")
    log_path = output_path.with_suffix(".out.log")
    err_path = output_path.with_suffix(".err.log")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    command = [
        sys.executable,
        "train_cnn.py",
        "--data-dir",
        str(args.data_dir),
        "--epochs",
        str(args.epochs),
        "--batch-size",
        str(args.batch_size),
        "--image-size",
        str(args.image_size),
        "--seed",
        str(args.seed),
        "--output",
        str(output_path),
        "--metrics-output",
        str(metrics_path),
        "--confusion-matrix-output",
        str(matrix_path),
        *command_args,
    ]
    if args.max_images_per_class is not None:
        command.extend(["--max-images-per-class", str(args.max_images_per_class)])

    print(f"Running {ablation['name']}")
    print(" ".join(command))
    with log_path.open("w", encoding="utf-8") as stdout:
        with err_path.open("w", encoding="utf-8") as stderr:
            subprocess.run(command, check=True, stdout=stdout, stderr=stderr)


def metric_summary(ablation: dict[str, object]) -> dict[str, object]:
    metrics_path = Path(ablation["metrics"])
    report = json.loads(metrics_path.read_text(encoding="utf-8"))
    test = report["test"]
    per_class = test.get("perClass", {})
    not_cocoa_leaf = per_class.get("not_cocoa_leaf")

    return {
        "configuration": ablation["name"],
        "accuracy": test["accuracy"],
        "macroF1": test["macroF1"],
        "notCocoaLeafRecall": (
            not_cocoa_leaf["recall"] if not_cocoa_leaf is not None else None
        ),
        "observation": ablation["observation"],
        "metricsPath": str(metrics_path),
        "testTotal": test["total"],
    }


def write_summary(args: argparse.Namespace) -> None:
    results = []
    missing = []
    for ablation in ABLATIONS:
        metrics_path = Path(ablation["metrics"])
        if metrics_path.exists():
            results.append(metric_summary(ablation))
        else:
            missing.append(str(metrics_path))

    summary = {
        "results": results,
        "missing": missing,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Saved ablation summary to {args.output}")
    if missing:
        print("Missing metrics:")
        for path in missing:
            print(f"  {path}")


def main() -> None:
    args = parse_args()
    for ablation in ABLATIONS:
        run_ablation(ablation, args)
        write_summary(args)


if __name__ == "__main__":
    main()
