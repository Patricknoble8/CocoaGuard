from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps


COCOA_CLASSES = ("cssvd", "anthracnose", "healthy")
SPECIES_GATE_CLASS_ORDER = ("cocoa", "not_cocoa")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Train CocoaGuard's cocoa-species rejection gate.",
    )
    parser.add_argument("--data-dir", type=Path, default=Path("data/cocoa-leaf"))
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("models/cocoa-species-gate.npz"),
    )
    parser.add_argument("--metrics-output", type=Path, default=None)
    parser.add_argument(
        "--cnn-model",
        type=Path,
        default=Path("models/cnn-cocoa-leaf-v1.keras"),
        help="Trained cocoa CNN whose penultimate feature layer is reused.",
    )
    parser.add_argument("--feature-layer", default="dense")
    parser.add_argument("--image-size", type=int, default=224)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--validation-split", type=float, default=0.20)
    parser.add_argument("--max-cocoa-per-class", type=int, default=250)
    parser.add_argument("--max-not-cocoa", type=int, default=750)
    parser.add_argument("--seed", type=int, default=1337)
    return parser.parse_args()


def image_files(directory: Path) -> list[Path]:
    return sorted(
        path
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )


def sample_paths(paths: list[Path], maximum: int, rng: random.Random) -> list[Path]:
    if maximum < 1:
        raise SystemExit("Sample limits must be at least 1.")
    if len(paths) <= maximum:
        return paths
    shuffled = list(paths)
    rng.shuffle(shuffled)
    return sorted(shuffled[:maximum])


def stratified_split(
    cocoa_paths: list[Path],
    non_cocoa_paths: list[Path],
    *,
    validation_split: float,
    rng: random.Random,
) -> tuple[list[tuple[Path, int]], list[tuple[Path, int]]]:
    if not 0.05 <= validation_split < 0.5:
        raise SystemExit("--validation-split must be between 0.05 and 0.5.")

    train_records: list[tuple[Path, int]] = []
    validation_records: list[tuple[Path, int]] = []
    for label, paths in enumerate((cocoa_paths, non_cocoa_paths)):
        shuffled = list(paths)
        rng.shuffle(shuffled)
        validation_count = max(1, round(len(shuffled) * validation_split))
        validation_records.extend((path, label) for path in shuffled[:validation_count])
        train_records.extend((path, label) for path in shuffled[validation_count:])
    rng.shuffle(train_records)
    rng.shuffle(validation_records)
    return train_records, validation_records


def load_images(paths: list[Path], image_size: int) -> np.ndarray:
    resampling = getattr(Image, "Resampling", Image).BILINEAR
    images: list[np.ndarray] = []
    for path in paths:
        with Image.open(path) as raw_image:
            image = ImageOps.exif_transpose(raw_image).convert("RGB")
            image = image.resize((image_size, image_size), resampling)
            images.append(np.asarray(image, dtype=np.float32) / 255.0)
    return np.asarray(images, dtype=np.float32)


def extract_features(
    feature_model,
    paths: list[Path],
    *,
    image_size: int,
    batch_size: int,
) -> np.ndarray:
    features: list[np.ndarray] = []
    for start in range(0, len(paths), batch_size):
        batch_paths = paths[start : start + batch_size]
        images = load_images(batch_paths, image_size)
        batch_features = np.asarray(feature_model(images), dtype=np.float32)
        features.append(batch_features.reshape((len(batch_paths), -1)))
        print(f"Extracted features: {min(start + batch_size, len(paths))}/{len(paths)}")
    return np.concatenate(features, axis=0)


def class_metrics(labels: np.ndarray, predictions: np.ndarray) -> dict[str, dict[str, float | int]]:
    metrics: dict[str, dict[str, float | int]] = {}
    for class_index, class_name in enumerate(SPECIES_GATE_CLASS_ORDER):
        true_positive = int(np.sum((labels == class_index) & (predictions == class_index)))
        false_positive = int(np.sum((labels != class_index) & (predictions == class_index)))
        false_negative = int(np.sum((labels == class_index) & (predictions != class_index)))
        support = int(np.sum(labels == class_index))
        precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
        recall = true_positive / support if support else 0.0
        metrics[class_name] = {
            "precision": round(precision, 6),
            "recall": round(recall, 6),
            "support": support,
        }
    return metrics


def main() -> None:
    args = parse_args()
    if args.image_size < 32:
        raise SystemExit("--image-size must be at least 32.")
    if args.batch_size < 1:
        raise SystemExit("--batch-size must be at least 1.")
    if args.epochs < 1:
        raise SystemExit("--epochs must be at least 1.")

    import tensorflow as tf

    rng = random.Random(args.seed)
    cocoa_by_class: dict[str, list[Path]] = {}
    for class_id in COCOA_CLASSES:
        paths = image_files(args.data_dir / class_id)
        if not paths:
            raise SystemExit(f"Missing cocoa images for {class_id}.")
        cocoa_by_class[class_id] = sample_paths(paths, args.max_cocoa_per_class, rng)

    non_cocoa_paths = image_files(args.data_dir / "not_cocoa_leaf")
    if not non_cocoa_paths:
        raise SystemExit("Missing not_cocoa_leaf images.")
    non_cocoa_paths = sample_paths(non_cocoa_paths, args.max_not_cocoa, rng)
    cocoa_paths = [path for paths in cocoa_by_class.values() for path in paths]
    train_records, validation_records = stratified_split(
        cocoa_paths,
        non_cocoa_paths,
        validation_split=args.validation_split,
        rng=rng,
    )

    print("Species gate split counts")
    print(
        "  train:",
        {
            SPECIES_GATE_CLASS_ORDER[label]: count
            for label, count in sorted(Counter(label for _, label in train_records).items())
        },
    )
    print(
        "  validation:",
        {
            SPECIES_GATE_CLASS_ORDER[label]: count
            for label, count in sorted(Counter(label for _, label in validation_records).items())
        },
    )

    if not args.cnn_model.exists():
        raise SystemExit(f"Cocoa CNN model not found: {args.cnn_model}")
    cocoa_cnn = tf.keras.models.load_model(args.cnn_model)
    try:
        feature_layer = cocoa_cnn.get_layer(args.feature_layer)
    except ValueError as exc:
        raise SystemExit(
            f"Cocoa CNN does not have feature layer {args.feature_layer!r}."
        ) from exc
    if len(feature_layer.output.shape) != 2:
        raise SystemExit("Species gate feature layer must produce a vector per image.")
    feature_model = tf.keras.Model(cocoa_cnn.input, feature_layer.output)
    train_features = extract_features(
        feature_model,
        [path for path, _ in train_records],
        image_size=args.image_size,
        batch_size=args.batch_size,
    )
    validation_features = extract_features(
        feature_model,
        [path for path, _ in validation_records],
        image_size=args.image_size,
        batch_size=args.batch_size,
    )
    train_labels = np.asarray([label for _, label in train_records], dtype=np.int32)
    validation_labels = np.asarray([label for _, label in validation_records], dtype=np.int32)

    head = tf.keras.Sequential(
        [
            tf.keras.Input(shape=(train_features.shape[1],)),
            tf.keras.layers.Dropout(0.20),
            tf.keras.layers.Dense(2, activation="softmax"),
        ],
        name="cocoa_species_gate_head",
    )
    head.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=args.learning_rate),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"],
    )
    history = head.fit(
        train_features,
        train_labels,
        validation_data=(validation_features, validation_labels),
        epochs=args.epochs,
        batch_size=min(args.batch_size, len(train_records)),
        verbose=2,
        callbacks=[
            tf.keras.callbacks.EarlyStopping(
                monitor="val_loss",
                patience=3,
                restore_best_weights=True,
            ),
        ],
    )

    probabilities = np.asarray(head.predict(validation_features, verbose=0), dtype=np.float32)
    predictions = np.argmax(probabilities, axis=1)
    kernel, bias = head.layers[-1].get_weights()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        args.output,
        kernel=kernel.astype(np.float32),
        bias=bias.astype(np.float32),
        class_order=np.asarray(SPECIES_GATE_CLASS_ORDER),
        image_size=np.asarray([args.image_size], dtype=np.int32),
        feature_layer=np.asarray([args.feature_layer]),
    )

    metrics = {
        "classOrder": list(SPECIES_GATE_CLASS_ORDER),
        "cnnModel": str(args.cnn_model),
        "featureLayer": args.feature_layer,
        "imageSize": args.image_size,
        "splitCounts": {
            "train": dict(Counter(SPECIES_GATE_CLASS_ORDER[label] for _, label in train_records)),
            "validation": dict(Counter(SPECIES_GATE_CLASS_ORDER[label] for _, label in validation_records)),
        },
        "validationAccuracy": round(float(np.mean(predictions == validation_labels)), 6),
        "classMetrics": class_metrics(validation_labels, predictions),
        "history": {name: [round(float(value), 6) for value in values] for name, values in history.history.items()},
    }
    metrics_path = args.metrics_output or args.output.with_suffix(".metrics.json")
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"Saved species gate to {args.output}")
    print(f"Saved metrics to {metrics_path}")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
