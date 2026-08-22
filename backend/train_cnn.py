from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from app.disease_catalog import (
    DISEASE_CLASS_ORDER,
    INVALID_UPLOAD_CLASS_ID,
    TRAINING_CLASS_ORDER,
)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

ImageRecord = tuple[Path, int]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Train and export the CocoaGuard CNN disease classifier.",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data/cocoa-leaf"),
        help=(
            "Dataset directory. Use either flat class folders or "
            "train/validation/test split folders."
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("models/cnn-cocoa-leaf-v2.keras"),
        help="Output path for the trained Keras model.",
    )
    parser.add_argument(
        "--metrics-output",
        type=Path,
        default=None,
        help="Optional JSON metrics report path.",
    )
    parser.add_argument(
        "--confusion-matrix-output",
        type=Path,
        default=None,
        help="Optional CSV confusion matrix path.",
    )
    parser.add_argument("--image-size", type=int, default=224)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--epochs", type=int, default=25)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument(
        "--backbone",
        choices=("mobilenetv2", "custom"),
        default="mobilenetv2",
        help=(
            "CNN feature extractor. MobileNetV2 is the production default; "
            "custom retains the original scratch CNN for experiments."
        ),
    )
    parser.add_argument(
        "--fine-tune-epochs",
        type=int,
        default=0,
        help=(
            "Additional low-learning-rate epochs after unfreezing the last "
            "MobileNetV2 layers. Use only with --backbone mobilenetv2."
        ),
    )
    parser.add_argument(
        "--fine-tune-layers",
        type=int,
        default=40,
        help="Number of MobileNetV2 layers to unfreeze during fine-tuning.",
    )
    parser.add_argument("--validation-split", type=float, default=0.15)
    parser.add_argument("--test-split", type=float, default=0.15)
    parser.add_argument("--seed", type=int, default=1337)
    parser.add_argument(
        "--max-images-per-class",
        type=int,
        default=None,
        help=(
            "Optional cap for flat class-folder datasets. Useful for quick "
            "experiments; omit for final training."
        ),
    )
    parser.add_argument(
        "--disable-class-weights",
        action="store_true",
        help="Train without class weights. Not recommended for imbalanced data.",
    )
    parser.add_argument(
        "--disable-image-augmentation",
        action="store_true",
        help="Train without random flip/rotation/zoom/contrast layers.",
    )
    parser.add_argument(
        "--exclude-rejection-class",
        action="store_true",
        help=(
            f"Train a closed-set model without the {INVALID_UPLOAD_CLASS_ID} "
            "class. This is for ablation only."
        ),
    )
    parser.add_argument(
        "--max-class-weight",
        type=float,
        default=20.0,
        help="Cap automatically computed class weights to avoid unstable training.",
    )
    parser.add_argument(
        "--min-class-images",
        type=int,
        default=500,
        help="Readiness warning threshold for disease/healthy classes.",
    )
    parser.add_argument(
        "--min-rejection-images",
        type=int,
        default=500,
        help=f"Readiness warning threshold for {INVALID_UPLOAD_CLASS_ID}.",
    )
    parser.add_argument(
        "--min-cassava-rejection-images",
        type=int,
        default=100,
        help=(
            "Minimum cassava images required in the rejection class before "
            "treating the model as production-ready."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print split counts, class weights, and readiness warnings without training.",
    )
    parser.add_argument(
        "--allow-unready-training",
        action="store_true",
        help=(
            "Allow training to continue even when dataset readiness warnings are "
            "present. Useful for experiments only."
        ),
    )
    parser.add_argument(
        "--show-model-summary",
        action="store_true",
        help="Print the full Keras model summary before training.",
    )
    return parser.parse_args()


def image_files(class_dir: Path) -> list[Path]:
    return sorted(
        path
        for path in class_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )


def collect_records(split_dir: Path, class_order: tuple[str, ...]) -> list[ImageRecord]:
    records: list[ImageRecord] = []
    missing = [
        class_id for class_id in class_order if not (split_dir / class_id).is_dir()
    ]
    if missing:
        raise SystemExit(
            f"{split_dir} is missing class folders: {', '.join(missing)}"
        )

    empty: list[str] = []
    for class_index, class_id in enumerate(class_order):
        paths = image_files(split_dir / class_id)
        if not paths:
            empty.append(class_id)
            continue
        records.extend((path, class_index) for path in paths)

    if empty:
        raise SystemExit(f"{split_dir} has empty class folders: {', '.join(empty)}")
    return records


def split_dataset_dirs(data_dir: Path) -> tuple[Path, Path, Path] | None:
    train_dir = data_dir / "train"
    validation_dir = data_dir / "validation"
    if not validation_dir.exists():
        validation_dir = data_dir / "val"
    test_dir = data_dir / "test"

    if train_dir.is_dir() or validation_dir.is_dir() or test_dir.is_dir():
        if not train_dir.is_dir() or not validation_dir.is_dir() or not test_dir.is_dir():
            raise SystemExit(
                "Split datasets must contain train, validation or val, and test "
                "directories."
            )
        return train_dir, validation_dir, test_dir
    return None


def collect_flat_records_by_class(
    data_dir: Path,
    class_order: tuple[str, ...],
) -> dict[int, list[Path]]:
    missing = [
        class_id for class_id in class_order if not (data_dir / class_id).is_dir()
    ]
    if missing:
        expected = ", ".join(class_order)
        raise SystemExit(
            "Dataset must contain class folders named "
            f"{expected}. Missing: {', '.join(missing)}"
        )

    records_by_class: dict[int, list[Path]] = {}
    empty: list[str] = []
    for class_index, class_id in enumerate(class_order):
        paths = image_files(data_dir / class_id)
        if not paths:
            empty.append(class_id)
        records_by_class[class_index] = paths

    if empty:
        raise SystemExit(
            "Dataset class folders must contain training images before CNN "
            f"training. Empty classes: {', '.join(empty)}"
        )
    return records_by_class


def limit_paths_by_class(
    records_by_class: dict[int, list[Path]],
    *,
    max_images_per_class: int | None,
    seed: int,
) -> dict[int, list[Path]]:
    if max_images_per_class is None:
        return records_by_class
    if max_images_per_class < 3:
        raise SystemExit("--max-images-per-class must be at least 3.")

    rng = random.Random(seed)
    limited: dict[int, list[Path]] = {}
    for class_index, paths in records_by_class.items():
        if len(paths) <= max_images_per_class:
            limited[class_index] = paths
            continue

        shuffled = list(paths)
        rng.shuffle(shuffled)
        limited[class_index] = sorted(shuffled[:max_images_per_class])
    return limited


def split_count(total: int, ratio: float) -> int:
    if ratio <= 0:
        return 0
    return max(1, int(round(total * ratio)))


def stratified_split(
    records_by_class: dict[int, list[Path]],
    *,
    validation_split: float,
    test_split: float,
    seed: int,
) -> tuple[list[ImageRecord], list[ImageRecord], list[ImageRecord]]:
    if validation_split < 0 or test_split < 0:
        raise SystemExit("Validation and test splits must be non-negative.")
    if validation_split + test_split >= 0.8:
        raise SystemExit("Validation plus test split must leave training data.")

    rng = random.Random(seed)
    train: list[ImageRecord] = []
    validation: list[ImageRecord] = []
    test: list[ImageRecord] = []

    for class_index, paths in records_by_class.items():
        shuffled = list(paths)
        rng.shuffle(shuffled)
        if len(shuffled) < 3:
            raise SystemExit(
                "Each class needs at least 3 images for train/validation/test "
                "splits. Add more images before training."
            )

        test_size = split_count(len(shuffled), test_split)
        validation_size = split_count(len(shuffled), validation_split)
        if test_size + validation_size >= len(shuffled):
            validation_size = max(1, len(shuffled) - test_size - 1)

        test_paths = shuffled[:test_size]
        validation_paths = shuffled[test_size : test_size + validation_size]
        train_paths = shuffled[test_size + validation_size :]

        train.extend((path, class_index) for path in train_paths)
        validation.extend((path, class_index) for path in validation_paths)
        test.extend((path, class_index) for path in test_paths)

    rng.shuffle(train)
    rng.shuffle(validation)
    rng.shuffle(test)
    return train, validation, test


def load_dataset_records(
    data_dir: Path,
    class_order: tuple[str, ...],
    args: argparse.Namespace,
) -> tuple[list[ImageRecord], list[ImageRecord], list[ImageRecord]]:
    if not data_dir.exists():
        raise SystemExit(f"Dataset directory not found: {data_dir}")

    split_dirs = split_dataset_dirs(data_dir)
    if split_dirs:
        train_dir, validation_dir, test_dir = split_dirs
        return (
            collect_records(train_dir, class_order),
            collect_records(validation_dir, class_order),
            collect_records(test_dir, class_order),
        )

    records_by_class = collect_flat_records_by_class(data_dir, class_order)
    records_by_class = limit_paths_by_class(
        records_by_class,
        max_images_per_class=args.max_images_per_class,
        seed=args.seed,
    )
    return stratified_split(
        records_by_class,
        validation_split=args.validation_split,
        test_split=args.test_split,
        seed=args.seed,
    )


def make_dataset(
    records: list[ImageRecord],
    *,
    image_size: int,
    batch_size: int,
    shuffle: bool,
    seed: int,
):
    import tensorflow as tf
    from PIL import Image, ImageOps

    paths = [str(path) for path, _ in records]
    labels = [label for _, label in records]
    dataset = tf.data.Dataset.from_tensor_slices((paths, labels))
    if shuffle:
        dataset = dataset.shuffle(
            buffer_size=len(records),
            seed=seed,
            reshuffle_each_iteration=True,
        )

    def load_with_pillow(path_value, label_value):
        path = Path(path_value.numpy().decode("utf-8"))
        with Image.open(path) as raw_image:
            image = ImageOps.exif_transpose(raw_image).convert("RGB")
            resampling = getattr(Image, "Resampling", Image).BILINEAR
            image = image.resize((image_size, image_size), resampling)
            array = np.asarray(image, dtype=np.float32) / 255.0
        return array, np.int32(label_value.numpy())

    def load_image(path, label):
        image, loaded_label = tf.py_function(
            load_with_pillow,
            [path, label],
            [tf.float32, tf.int32],
        )
        image.set_shape((image_size, image_size, 3))
        loaded_label.set_shape(())
        return image, loaded_label

    autotune = tf.data.AUTOTUNE
    return dataset.map(load_image, num_parallel_calls=autotune).batch(
        batch_size,
    ).prefetch(autotune)


def build_model(
    image_size: int,
    class_count: int,
    *,
    learning_rate: float,
    use_augmentation: bool = True,
    backbone: str = "mobilenetv2",
):
    import tensorflow as tf
    from tensorflow.keras import layers

    inputs = tf.keras.Input(shape=(image_size, image_size, 3))
    if use_augmentation:
        x = layers.RandomFlip("horizontal")(inputs)
        x = layers.RandomRotation(0.05)(x)
        x = layers.RandomZoom(0.1)(x)
        x = layers.RandomContrast(0.15)(x)
    else:
        x = inputs

    if backbone == "mobilenetv2":
        x = layers.Rescaling(scale=2.0, offset=-1.0, name="mobilenet_input")(x)
        feature_extractor = tf.keras.applications.MobileNetV2(
            include_top=False,
            weights="imagenet",
            input_shape=(image_size, image_size, 3),
        )
        feature_extractor.trainable = False
        x = feature_extractor(x, training=False)
        x = layers.GlobalAveragePooling2D(name="global_average_pooling")(x)
        x = layers.Dropout(0.25)(x)
        x = layers.Dense(256, activation="relu", name="dense")(x)
        x = layers.Dropout(0.35)(x)
        outputs = layers.Dense(class_count, activation="softmax", name="classify")(x)
        model_name = "cocoa_leaf_cnn_mobilenetv2"
    elif backbone == "custom":
        for filters in (32, 64, 128, 192):
            x = layers.Conv2D(filters, 3, padding="same", use_bias=False)(x)
            x = layers.BatchNormalization()(x)
            x = layers.Activation("relu")(x)
            x = layers.Conv2D(filters, 3, padding="same", use_bias=False)(x)
            x = layers.BatchNormalization()(x)
            x = layers.Activation("relu")(x)
            x = layers.MaxPooling2D()(x)
            x = layers.Dropout(0.15)(x)

        x = layers.GlobalAveragePooling2D()(x)
        x = layers.Dense(256, activation="relu", name="dense")(x)
        x = layers.Dropout(0.35)(x)
        outputs = layers.Dense(class_count, activation="softmax", name="classify")(x)
        model_name = "cocoa_leaf_cnn_custom"
    else:
        raise ValueError(f"Unsupported CNN backbone: {backbone}")

    model = tf.keras.Model(inputs, outputs, name=model_name)
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=learning_rate),
        loss="sparse_categorical_crossentropy",
        metrics=[
            tf.keras.metrics.SparseCategoricalAccuracy(name="accuracy"),
            tf.keras.metrics.SparseTopKCategoricalAccuracy(
                k=min(2, class_count),
                name="top2_accuracy",
            ),
        ],
    )
    return model


def records_summary(
    records: list[ImageRecord],
    class_order: tuple[str, ...],
) -> dict[str, int]:
    counts = Counter(label for _, label in records)
    return {class_id: counts[index] for index, class_id in enumerate(class_order)}


def combined_records(*record_groups: list[ImageRecord]) -> list[ImageRecord]:
    return [record for records in record_groups for record in records]


def compute_class_weights(
    train_records: list[ImageRecord],
    class_order: tuple[str, ...],
    *,
    max_class_weight: float,
) -> dict[int, float]:
    if max_class_weight <= 0:
        raise SystemExit("--max-class-weight must be greater than zero.")

    counts = Counter(label for _, label in train_records)
    total = sum(counts.values())
    class_count = len(class_order)
    weights: dict[int, float] = {}

    for class_index in range(class_count):
        count = counts[class_index]
        if count <= 0:
            raise SystemExit(
                f"Training split has no images for {class_order[class_index]}."
            )
        balanced_weight = total / (class_count * count)
        weights[class_index] = round(float(min(balanced_weight, max_class_weight)), 6)

    return weights


def class_weight_summary(
    class_weights: dict[int, float],
    class_order: tuple[str, ...],
) -> dict[str, float]:
    return {
        class_order[class_index]: weight
        for class_index, weight in sorted(class_weights.items())
    }


def cassava_rejection_paths(records: list[ImageRecord]) -> set[Path]:
    """Find cassava negatives using both the legacy filename and importer metadata."""
    cassava_paths = {path for path, _ in records if "cassava" in str(path).lower()}
    provenance_cache: dict[Path, dict] = {}

    for path, _ in records:
        rejection_root = next(
            (parent for parent in path.parents if parent.name == INVALID_UPLOAD_CLASS_ID),
            None,
        )
        if rejection_root is None:
            continue
        if rejection_root not in provenance_cache:
            provenance_file = rejection_root / "provenance.json"
            try:
                payload = json.loads(provenance_file.read_text(encoding="utf-8"))
            except (FileNotFoundError, json.JSONDecodeError):
                payload = {}
            images = payload.get("images") if isinstance(payload, dict) else {}
            provenance_cache[rejection_root] = images if isinstance(images, dict) else {}

        metadata = provenance_cache[rejection_root].get(path.name, {})
        if "cassava" in metadata.get("tags", []):
            cassava_paths.add(path)

    return cassava_paths


def dataset_readiness_warnings(
    *,
    train_records: list[ImageRecord],
    validation_records: list[ImageRecord],
    test_records: list[ImageRecord],
    class_order: tuple[str, ...],
    min_class_images: int,
    min_rejection_images: int,
    min_cassava_rejection_images: int = 100,
) -> list[str]:
    all_records = combined_records(train_records, validation_records, test_records)
    total_counts = records_summary(all_records, class_order)
    train_counts = records_summary(train_records, class_order)
    validation_counts = records_summary(validation_records, class_order)
    test_counts = records_summary(test_records, class_order)

    warnings: list[str] = []
    for class_id, total_count in total_counts.items():
        minimum = (
            min_rejection_images
            if class_id == INVALID_UPLOAD_CLASS_ID
            else min_class_images
        )
        if total_count < minimum:
            warnings.append(
                f"{class_id} has {total_count} images; collect at least "
                f"{minimum} before treating the model as production-ready."
            )

    if INVALID_UPLOAD_CLASS_ID in class_order:
        rejection_records = [
            (path, label)
            for path, label in all_records
            if class_order[label] == INVALID_UPLOAD_CLASS_ID
        ]
        cassava_records = cassava_rejection_paths(rejection_records)
        cassava_count = len(cassava_records)
        if cassava_count < min_cassava_rejection_images:
            warnings.append(
                "not_cocoa_leaf has "
                f"{cassava_count} cassava image(s); collect at least "
                f"{min_cassava_rejection_images} before treating the model "
                "as production-ready."
            )

    non_zero_counts = [count for count in total_counts.values() if count > 0]
    if non_zero_counts:
        imbalance_ratio = max(non_zero_counts) / min(non_zero_counts)
        if imbalance_ratio > 10:
            warnings.append(
                "Dataset is heavily imbalanced "
                f"({imbalance_ratio:.1f}:1 largest-to-smallest class). "
                "Use class weights and collect more minority-class images."
            )

    for split_name, split_counts in (
        ("train", train_counts),
        ("validation", validation_counts),
        ("test", test_counts),
    ):
        for class_id, count in split_counts.items():
            if count < 10:
                warnings.append(
                    f"{split_name} split has only {count} {class_id} image(s); "
                    "metrics for that class will be noisy."
                )

    return warnings


def enforce_dataset_readiness(
    warnings: list[str],
    *,
    allow_unready_training: bool,
) -> None:
    if warnings and not allow_unready_training:
        raise SystemExit(
            "Dataset is not ready for training. Resolve the warnings above or "
            "rerun with --allow-unready-training for experimentation only."
        )


def print_dry_run_report(
    *,
    train_records: list[ImageRecord],
    validation_records: list[ImageRecord],
    test_records: list[ImageRecord],
    class_order: tuple[str, ...],
    class_weights: dict[int, float],
    warnings: list[str],
) -> None:
    print("Dataset split counts")
    for split_name, records in (
        ("train", train_records),
        ("validation", validation_records),
        ("test", test_records),
    ):
        print(f"  {split_name}: {records_summary(records, class_order)}")

    if class_weights:
        print("Class weights")
        print(f"  {class_weight_summary(class_weights, class_order)}")
    else:
        print("Class weights disabled")

    if warnings:
        print("Readiness warnings")
        for warning in warnings:
            print(f"  warning: {warning}")
    else:
        print("No dataset readiness warnings.")


def confusion_matrix(
    y_true: list[int],
    y_pred: list[int],
    class_count: int,
) -> np.ndarray:
    matrix = np.zeros((class_count, class_count), dtype=np.int64)
    for actual, predicted in zip(y_true, y_pred, strict=True):
        matrix[actual, predicted] += 1
    return matrix


def class_metrics(
    matrix: np.ndarray,
    class_order: tuple[str, ...],
) -> dict[str, dict[str, float | int]]:
    metrics: dict[str, dict[str, float | int]] = {}
    for index, class_id in enumerate(class_order):
        true_positive = int(matrix[index, index])
        false_positive = int(matrix[:, index].sum() - true_positive)
        false_negative = int(matrix[index, :].sum() - true_positive)
        support = int(matrix[index, :].sum())

        precision = (
            true_positive / (true_positive + false_positive)
            if true_positive + false_positive
            else 0.0
        )
        recall = (
            true_positive / (true_positive + false_negative)
            if true_positive + false_negative
            else 0.0
        )
        f1_score = (
            (2 * precision * recall) / (precision + recall)
            if precision + recall
            else 0.0
        )

        metrics[class_id] = {
            "precision": round(float(precision), 6),
            "recall": round(float(recall), 6),
            "f1": round(float(f1_score), 6),
            "support": support,
        }
    return metrics


def binary_roc_curve(y_true: np.ndarray, y_score: np.ndarray) -> tuple[list[float], list[float]]:
    positives = int(np.sum(y_true == 1))
    negatives = int(np.sum(y_true == 0))
    thresholds = np.r_[np.inf, np.sort(np.unique(y_score))[::-1]]

    false_positive_rate: list[float] = []
    true_positive_rate: list[float] = []

    for threshold in thresholds:
        predicted_positive = y_score >= threshold
        true_positive = int(np.sum(predicted_positive & (y_true == 1)))
        false_positive = int(np.sum(predicted_positive & (y_true == 0)))

        true_positive_rate.append(
            true_positive / positives if positives else 0.0,
        )
        false_positive_rate.append(
            false_positive / negatives if negatives else 0.0,
        )

    if false_positive_rate[-1] != 1.0 or true_positive_rate[-1] != 1.0:
        false_positive_rate.append(1.0)
        true_positive_rate.append(1.0)

    return false_positive_rate, true_positive_rate


def multiclass_roc_data(
    y_true: list[int],
    y_score: list[list[float]],
    class_order: tuple[str, ...],
) -> dict[str, object]:
    true_array = np.asarray(y_true, dtype=np.int32)
    score_array = np.asarray(y_score, dtype=np.float32)

    per_class: dict[str, dict[str, object]] = {}
    auc_values: list[float] = []
    weighted_auc_total = 0.0
    weighted_support_total = 0

    for class_index, class_id in enumerate(class_order):
        binary_true = (true_array == class_index).astype(np.int32)
        binary_scores = score_array[:, class_index]
        false_positive_rate, true_positive_rate = binary_roc_curve(
            binary_true,
            binary_scores,
        )
        auc_value = float(np.trapezoid(true_positive_rate, false_positive_rate))
        support = int(np.sum(binary_true))

        per_class[class_id] = {
            "fpr": [round(float(value), 6) for value in false_positive_rate],
            "tpr": [round(float(value), 6) for value in true_positive_rate],
            "auc": round(auc_value, 6),
            "support": support,
        }
        auc_values.append(auc_value)
        weighted_auc_total += auc_value * support
        weighted_support_total += support

    macro_auc = float(np.mean(auc_values)) if auc_values else 0.0
    weighted_auc = (
        weighted_auc_total / weighted_support_total
        if weighted_support_total
        else 0.0
    )

    return {
        "macroAuc": round(macro_auc, 6),
        "weightedAuc": round(weighted_auc, 6),
        "perClass": per_class,
    }


def aggregate_metrics(
    per_class: dict[str, dict[str, float | int]],
) -> dict[str, float]:
    total_support = sum(int(values["support"]) for values in per_class.values())
    macro_precision = float(
        np.mean([float(values["precision"]) for values in per_class.values()])
    )
    macro_recall = float(
        np.mean([float(values["recall"]) for values in per_class.values()])
    )
    macro_f1 = float(np.mean([float(values["f1"]) for values in per_class.values()]))

    weighted_f1 = 0.0
    if total_support:
        weighted_f1 = sum(
            float(values["f1"]) * int(values["support"])
            for values in per_class.values()
        ) / total_support

    return {
        "macroPrecision": round(macro_precision, 6),
        "macroRecall": round(macro_recall, 6),
        "macroF1": round(macro_f1, 6),
        "weightedF1": round(float(weighted_f1), 6),
    }


def write_confusion_matrix_csv(
    output_path: Path,
    matrix: np.ndarray,
    class_order: tuple[str, ...],
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["actual\\predicted", *class_order])
        for class_id, row in zip(class_order, matrix.tolist(), strict=True):
            writer.writerow([class_id, *row])


def evaluate_and_write_reports(
    *,
    model,
    test_ds,
    history,
    train_records: list[ImageRecord],
    validation_records: list[ImageRecord],
    test_records: list[ImageRecord],
    class_order: tuple[str, ...],
    class_weights: dict[int, float],
    dataset_warnings: list[str],
    rejection_class: str | None,
    metrics_output: Path,
    confusion_matrix_output: Path,
) -> None:
    test_metrics = {
        key: round(float(value), 6)
        for key, value in model.evaluate(test_ds, verbose=0, return_dict=True).items()
    }

    y_true: list[int] = []
    y_pred: list[int] = []
    y_score: list[list[float]] = []
    for images, labels in test_ds:
        probabilities = model.predict(images, verbose=0)
        y_true.extend(int(value) for value in labels.numpy().tolist())
        y_pred.extend(int(value) for value in np.argmax(probabilities, axis=1).tolist())
        y_score.extend(
            [round(float(value), 6) for value in row]
            for row in probabilities.tolist()
        )

    matrix = confusion_matrix(y_true, y_pred, len(class_order))
    per_class = class_metrics(matrix, class_order)
    correct = int(np.trace(matrix))
    total = int(matrix.sum())
    roc = multiclass_roc_data(y_true, y_score, class_order)

    report = {
        "classOrder": list(class_order),
        "rejectionClass": rejection_class,
        "classWeights": class_weight_summary(class_weights, class_order),
        "datasetWarnings": dataset_warnings,
        "splitCounts": {
            "train": records_summary(train_records, class_order),
            "validation": records_summary(validation_records, class_order),
            "test": records_summary(test_records, class_order),
        },
        "test": {
            **test_metrics,
            "correct": correct,
            "total": total,
            **aggregate_metrics(per_class),
            "roc": roc,
            "perClass": per_class,
        },
        "trainingHistory": {
            key: [round(float(value), 6) for value in values]
            for key, values in history.history.items()
        },
    }

    metrics_output.parent.mkdir(parents=True, exist_ok=True)
    metrics_output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    write_confusion_matrix_csv(confusion_matrix_output, matrix, class_order)


def append_history(primary_history, additional_history) -> None:
    for name, values in additional_history.history.items():
        primary_history.history.setdefault(name, []).extend(values)


def main() -> None:
    args = parse_args()
    if args.fine_tune_epochs < 0:
        raise SystemExit("--fine-tune-epochs cannot be negative.")
    if args.fine_tune_layers < 1:
        raise SystemExit("--fine-tune-layers must be at least 1.")
    if args.fine_tune_epochs and args.backbone != "mobilenetv2":
        raise SystemExit(
            "--fine-tune-epochs requires --backbone mobilenetv2.",
        )
    class_order = tuple(
        DISEASE_CLASS_ORDER if args.exclude_rejection_class else TRAINING_CLASS_ORDER
    )
    rejection_class = None if args.exclude_rejection_class else INVALID_UPLOAD_CLASS_ID
    train_records, validation_records, test_records = load_dataset_records(
        args.data_dir,
        class_order,
        args,
    )
    class_weights = (
        {}
        if args.disable_class_weights
        else compute_class_weights(
            train_records,
            class_order,
            max_class_weight=args.max_class_weight,
        )
    )
    dataset_warnings = dataset_readiness_warnings(
        train_records=train_records,
        validation_records=validation_records,
        test_records=test_records,
        class_order=class_order,
        min_class_images=args.min_class_images,
        min_rejection_images=args.min_rejection_images,
        min_cassava_rejection_images=args.min_cassava_rejection_images,
    )
    if args.dry_run:
        print_dry_run_report(
            train_records=train_records,
            validation_records=validation_records,
            test_records=test_records,
            class_order=class_order,
            class_weights=class_weights,
            warnings=dataset_warnings,
        )
        return

    enforce_dataset_readiness(
        dataset_warnings,
        allow_unready_training=args.allow_unready_training,
    )

    for warning in dataset_warnings:
        print(f"warning: {warning}")

    import tensorflow as tf

    tf.keras.utils.set_random_seed(args.seed)

    train_ds = make_dataset(
        train_records,
        image_size=args.image_size,
        batch_size=args.batch_size,
        shuffle=True,
        seed=args.seed,
    )
    val_ds = make_dataset(
        validation_records,
        image_size=args.image_size,
        batch_size=args.batch_size,
        shuffle=False,
        seed=args.seed,
    )
    test_ds = make_dataset(
        test_records,
        image_size=args.image_size,
        batch_size=args.batch_size,
        shuffle=False,
        seed=args.seed,
    )

    model = build_model(
        args.image_size,
        len(class_order),
        learning_rate=args.learning_rate,
        use_augmentation=not args.disable_image_augmentation,
        backbone=args.backbone,
    )
    if args.show_model_summary:
        model.summary()

    callbacks = [
        tf.keras.callbacks.EarlyStopping(
            monitor="val_accuracy",
            patience=5,
            restore_best_weights=True,
        ),
        tf.keras.callbacks.ReduceLROnPlateau(
            monitor="val_loss",
            factor=0.5,
            patience=2,
            min_lr=1e-6,
        ),
    ]

    history = model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=args.epochs,
        callbacks=callbacks,
        class_weight=class_weights or None,
    )

    if args.fine_tune_epochs:
        try:
            feature_extractor = model.get_layer("mobilenetv2_1.00_224")
        except ValueError as exc:
            raise RuntimeError("MobileNetV2 feature extractor is unavailable.") from exc
        feature_extractor.trainable = True
        for layer in feature_extractor.layers[:-args.fine_tune_layers]:
            layer.trainable = False

        model.compile(
            optimizer=tf.keras.optimizers.Adam(learning_rate=args.learning_rate * 0.1),
            loss="sparse_categorical_crossentropy",
            metrics=[
                tf.keras.metrics.SparseCategoricalAccuracy(name="accuracy"),
                tf.keras.metrics.SparseTopKCategoricalAccuracy(
                    k=min(2, len(class_order)),
                    name="top2_accuracy",
                ),
            ],
        )
        fine_tune_history = model.fit(
            train_ds,
            validation_data=val_ds,
            epochs=args.fine_tune_epochs,
            callbacks=callbacks,
            class_weight=class_weights or None,
        )
        append_history(history, fine_tune_history)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    model.save(args.output)

    labels_path = args.output.with_suffix(".labels.json")
    labels_path.write_text(
        json.dumps(
            {
                "class_order": list(class_order),
                "rejection_class": rejection_class,
                "image_size": args.image_size,
                "class_weights": class_weight_summary(class_weights, class_order),
                "dataset_warnings": dataset_warnings,
                "use_image_augmentation": not args.disable_image_augmentation,
                "backbone": args.backbone,
                "fine_tune_epochs": args.fine_tune_epochs,
                "fine_tune_layers": args.fine_tune_layers,
                "exclude_rejection_class": args.exclude_rejection_class,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    metrics_output = args.metrics_output or args.output.with_suffix(".metrics.json")
    confusion_matrix_output = (
        args.confusion_matrix_output
        or args.output.with_suffix(".confusion-matrix.csv")
    )
    evaluate_and_write_reports(
        model=model,
        test_ds=test_ds,
        history=history,
        train_records=train_records,
        validation_records=validation_records,
        test_records=test_records,
        class_order=class_order,
        class_weights=class_weights,
        dataset_warnings=dataset_warnings,
        rejection_class=rejection_class,
        metrics_output=metrics_output,
        confusion_matrix_output=confusion_matrix_output,
    )

    print(f"Saved CNN model to {args.output}")
    print(f"Saved class order to {labels_path}")
    print(f"Saved metrics report to {metrics_output}")
    print(f"Saved confusion matrix to {confusion_matrix_output}")


if __name__ == "__main__":
    main()
