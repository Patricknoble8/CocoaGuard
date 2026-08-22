from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path

import numpy as np


COCOA_CLASSES = ("cssvd", "anthracnose", "healthy")
SPECIES_GATE_CLASS_ORDER = ("cocoa", "not_cocoa")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
ImageRecord = tuple[Path, int]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Train CocoaGuard's dedicated cocoa-species rejection model.",
    )
    parser.add_argument("--data-dir", type=Path, default=Path("data/cocoa-leaf"))
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("models/cocoa-species-gate-v2.keras"),
    )
    parser.add_argument("--metrics-output", type=Path, default=None)
    parser.add_argument("--image-size", type=int, default=224)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--epochs", type=int, default=18)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument(
        "--not-cocoa-weight",
        type=float,
        default=1.0,
        help=(
            "Relative training weight for rejection examples. Values above 1 "
            "favor rejecting non-cocoa images over accepting them."
        ),
    )
    parser.add_argument(
        "--fine-tune-epochs",
        type=int,
        default=0,
        help="Additional low-learning-rate epochs after unfreezing MobileNetV2.",
    )
    parser.add_argument(
        "--fine-tune-layers",
        type=int,
        default=40,
        help="Number of final MobileNetV2 layers to unfreeze for fine-tuning.",
    )
    parser.add_argument("--validation-split", type=float, default=0.20)
    parser.add_argument("--max-cocoa-per-class", type=int, default=300)
    parser.add_argument("--max-not-cocoa", type=int, default=900)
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
) -> tuple[list[ImageRecord], list[ImageRecord]]:
    if not 0.05 <= validation_split < 0.5:
        raise SystemExit("--validation-split must be between 0.05 and 0.5.")

    train_records: list[ImageRecord] = []
    validation_records: list[ImageRecord] = []
    for label, paths in enumerate((cocoa_paths, non_cocoa_paths)):
        shuffled = list(paths)
        rng.shuffle(shuffled)
        validation_count = max(1, round(len(shuffled) * validation_split))
        validation_records.extend((path, label) for path in shuffled[:validation_count])
        train_records.extend((path, label) for path in shuffled[validation_count:])
    rng.shuffle(train_records)
    rng.shuffle(validation_records)
    return train_records, validation_records


def make_dataset(
    records: list[ImageRecord],
    *,
    image_size: int,
    batch_size: int,
    training: bool,
):
    import tensorflow as tf

    paths = [str(path) for path, _ in records]
    labels = [label for _, label in records]
    dataset = tf.data.Dataset.from_tensor_slices((paths, labels))
    if training:
        dataset = dataset.shuffle(len(records), reshuffle_each_iteration=True)

    def decode(path: "tf.Tensor", label: "tf.Tensor"):
        image = tf.io.decode_image(tf.io.read_file(path), channels=3, expand_animations=False)
        image.set_shape((None, None, 3))
        image = tf.image.resize(image, (image_size, image_size), antialias=True)
        image = tf.cast(image, tf.float32) / 255.0
        return image, label

    return dataset.map(decode, num_parallel_calls=tf.data.AUTOTUNE).batch(
        batch_size,
    ).prefetch(tf.data.AUTOTUNE)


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


def build_model(image_size: int, learning_rate: float):
    import tensorflow as tf

    inputs = tf.keras.Input(shape=(image_size, image_size, 3), name="image")
    augmentation = tf.keras.Sequential(
        [
            tf.keras.layers.RandomFlip("horizontal"),
            tf.keras.layers.RandomRotation(0.08),
            tf.keras.layers.RandomZoom(0.12),
            tf.keras.layers.RandomContrast(0.10),
        ],
        name="augmentation",
    )
    x = augmentation(inputs)
    x = tf.keras.layers.Rescaling(scale=2.0, offset=-1.0, name="mobilenet_input")(x)
    backbone = tf.keras.applications.MobileNetV2(
        include_top=False,
        weights="imagenet",
        input_shape=(image_size, image_size, 3),
        name="mobilenetv2",
    )
    backbone.trainable = False
    x = backbone(x, training=False)
    x = tf.keras.layers.GlobalAveragePooling2D(name="features")(x)
    x = tf.keras.layers.Dropout(0.25)(x)
    outputs = tf.keras.layers.Dense(
        len(SPECIES_GATE_CLASS_ORDER),
        activation="softmax",
        name="species",
    )(x)
    model = tf.keras.Model(inputs, outputs, name="cocoa_species_gate_v2")
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=learning_rate),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"],
    )
    return model, backbone


def fine_tune_backbone(model, backbone, *, layers: int, learning_rate: float) -> None:
    import tensorflow as tf

    if layers < 1:
        raise SystemExit("--fine-tune-layers must be positive when fine-tuning.")

    backbone.trainable = True
    for layer in backbone.layers[:-layers]:
        layer.trainable = False
    for layer in backbone.layers[-layers:]:
        if isinstance(layer, tf.keras.layers.BatchNormalization):
            layer.trainable = False

    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=learning_rate),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"],
    )


def main() -> None:
    args = parse_args()
    if args.image_size < 96:
        raise SystemExit("--image-size must be at least 96.")
    if args.batch_size < 1 or args.epochs < 1:
        raise SystemExit("--batch-size and --epochs must be positive.")
    if args.not_cocoa_weight <= 0:
        raise SystemExit("--not-cocoa-weight must be positive.")
    if args.fine_tune_epochs < 0:
        raise SystemExit("--fine-tune-epochs cannot be negative.")

    import tensorflow as tf

    tf.keras.utils.set_random_seed(args.seed)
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
    print("Species classifier split counts")
    for split_name, records in (("train", train_records), ("validation", validation_records)):
        print(
            f"  {split_name}:",
            dict(Counter(SPECIES_GATE_CLASS_ORDER[label] for _, label in records)),
        )

    train_dataset = make_dataset(
        train_records,
        image_size=args.image_size,
        batch_size=args.batch_size,
        training=True,
    )
    validation_dataset = make_dataset(
        validation_records,
        image_size=args.image_size,
        batch_size=args.batch_size,
        training=False,
    )
    model, backbone = build_model(args.image_size, args.learning_rate)
    class_weight = {0: 1.0, 1: args.not_cocoa_weight}
    callbacks = [
        tf.keras.callbacks.EarlyStopping(
            monitor="val_loss",
            patience=4,
            restore_best_weights=True,
        ),
    ]
    history = model.fit(
        train_dataset,
        validation_data=validation_dataset,
        epochs=args.epochs,
        verbose=2,
        callbacks=callbacks,
        class_weight=class_weight,
    )
    if args.fine_tune_epochs:
        fine_tune_backbone(
            model,
            backbone,
            layers=args.fine_tune_layers,
            learning_rate=args.learning_rate / 10,
        )
        fine_tune_history = model.fit(
            train_dataset,
            validation_data=validation_dataset,
            epochs=args.fine_tune_epochs,
            verbose=2,
            callbacks=callbacks,
            class_weight=class_weight,
        )
        for name, values in fine_tune_history.history.items():
            history.history.setdefault(name, []).extend(values)

    validation_probabilities = np.asarray(model.predict(validation_dataset, verbose=0))
    validation_labels = np.asarray([label for _, label in validation_records])
    predictions = np.argmax(validation_probabilities, axis=1)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    model.save(args.output)

    metrics = {
        "classOrder": list(SPECIES_GATE_CLASS_ORDER),
        "backbone": "MobileNetV2 ImageNet",
        "notCocoaWeight": args.not_cocoa_weight,
        "fineTuneEpochs": args.fine_tune_epochs,
        "fineTuneLayers": args.fine_tune_layers if args.fine_tune_epochs else 0,
        "imageSize": args.image_size,
        "splitCounts": {
            "train": dict(Counter(SPECIES_GATE_CLASS_ORDER[label] for _, label in train_records)),
            "validation": dict(Counter(SPECIES_GATE_CLASS_ORDER[label] for _, label in validation_records)),
        },
        "validationAccuracy": round(float(np.mean(predictions == validation_labels)), 6),
        "classMetrics": class_metrics(validation_labels, predictions),
        "history": {
            name: [round(float(value), 6) for value in values]
            for name, values in history.history.items()
        },
    }
    metrics_path = args.metrics_output or args.output.with_suffix(".metrics.json")
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"Saved species classifier to {args.output}")
    print(f"Saved metrics to {metrics_path}")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
