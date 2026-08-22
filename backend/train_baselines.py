from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Callable

import numpy as np

from app.disease_catalog import INVALID_UPLOAD_CLASS_ID, TRAINING_CLASS_ORDER
from train_cnn import (
    class_weight_summary,
    compute_class_weights,
    dataset_readiness_warnings,
    enforce_dataset_readiness,
    evaluate_and_write_reports,
    load_dataset_records,
    make_dataset,
    records_summary,
)


BaselineBuilder = Callable[[int, int, str | None, float, int], object]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Train MobileNetV2, ResNet50, and EfficientNetB0 baselines using "
            "the same CocoaGuard dataset split and metrics as train_cnn.py."
        ),
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data/cocoa-leaf"),
        help="Dataset directory. Matches train_cnn.py.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("models/baselines"),
        help="Directory for baseline models, labels, metrics, and matrices.",
    )
    parser.add_argument(
        "--comparison-output",
        type=Path,
        default=Path("models/baselines/baseline-comparison.json"),
        help="Combined comparison report path.",
    )
    parser.add_argument(
        "--models",
        nargs="+",
        choices=("mobilenetv2", "resnet50", "efficientnetb0"),
        default=("mobilenetv2", "resnet50", "efficientnetb0"),
        help="Baseline architectures to train.",
    )
    parser.add_argument("--image-size", type=int, default=224)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--epochs", type=int, default=25)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument(
        "--training-mode",
        choices=("feature-extraction", "end-to-end"),
        default="feature-extraction",
        help=(
            "feature-extraction caches frozen application features before "
            "training the head; end-to-end recomputes the frozen base each epoch."
        ),
    )
    parser.add_argument(
        "--weights",
        choices=("imagenet", "none"),
        default="imagenet",
        help="Use ImageNet pretrained weights or initialize from scratch.",
    )
    parser.add_argument(
        "--fine-tune-layers",
        type=int,
        default=0,
        help=(
            "Number of final application layers to unfreeze. Default trains "
            "only the classification head."
        ),
    )
    parser.add_argument("--validation-split", type=float, default=0.15)
    parser.add_argument("--test-split", type=float, default=0.15)
    parser.add_argument("--seed", type=int, default=1337)
    parser.add_argument(
        "--max-images-per-class",
        type=int,
        default=None,
        help="Optional cap for quick experiments. Omit for final baselines.",
    )
    parser.add_argument(
        "--disable-class-weights",
        action="store_true",
        help="Train without class weights. Not recommended for this dataset.",
    )
    parser.add_argument(
        "--max-class-weight",
        type=float,
        default=20.0,
        help="Cap automatically computed class weights.",
    )
    parser.add_argument("--min-class-images", type=int, default=500)
    parser.add_argument("--min-rejection-images", type=int, default=500)
    parser.add_argument(
        "--allow-unready-training",
        action="store_true",
        help="Allow training despite readiness warnings.",
    )
    parser.add_argument(
        "--include-proposed",
        type=Path,
        default=Path("models/cnn-cocoa-leaf-v1.metrics.json"),
        help="Existing proposed CNN metrics JSON to include in the comparison.",
    )
    parser.add_argument(
        "--show-model-summary",
        action="store_true",
        help="Print the full Keras model summary before each baseline run.",
    )
    return parser.parse_args()


def set_base_trainability(base_model, fine_tune_layers: int) -> None:
    import tensorflow as tf

    if fine_tune_layers < 0:
        raise SystemExit("--fine-tune-layers must be zero or greater.")

    if fine_tune_layers == 0:
        base_model.trainable = False
        return

    base_model.trainable = True
    trainable_start = max(0, len(base_model.layers) - fine_tune_layers)
    for index, layer in enumerate(base_model.layers):
        layer.trainable = index >= trainable_start
        if isinstance(layer, tf.keras.layers.BatchNormalization):
            layer.trainable = False


def build_application_model(
    *,
    name: str,
    application,
    preprocess_input,
    image_size: int,
    class_count: int,
    weights: str | None,
    learning_rate: float,
    fine_tune_layers: int,
):
    import tensorflow as tf
    from tensorflow.keras import layers

    inputs = tf.keras.Input(shape=(image_size, image_size, 3))
    x = layers.RandomFlip("horizontal")(inputs)
    x = layers.RandomRotation(0.05)(x)
    x = layers.RandomZoom(0.1)(x)
    x = layers.RandomContrast(0.15)(x)
    x = layers.Rescaling(255.0)(x)
    x = layers.Lambda(preprocess_input, name=f"{name}_preprocess")(x)

    base_model = application(
        include_top=False,
        weights=weights,
        input_shape=(image_size, image_size, 3),
    )
    set_base_trainability(base_model, fine_tune_layers)

    x = base_model(x, training=False)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dense(256, activation="relu")(x)
    x = layers.Dropout(0.35)(x)
    outputs = layers.Dense(class_count, activation="softmax")(x)

    model = tf.keras.Model(inputs, outputs, name=f"cocoa_leaf_{name}")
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


def baseline_builders() -> dict[str, BaselineBuilder]:
    from tensorflow.keras.applications import EfficientNetB0, MobileNetV2, ResNet50
    from tensorflow.keras.applications.efficientnet import (
        preprocess_input as efficientnet_preprocess,
    )
    from tensorflow.keras.applications.mobilenet_v2 import (
        preprocess_input as mobilenetv2_preprocess,
    )
    from tensorflow.keras.applications.resnet50 import (
        preprocess_input as resnet50_preprocess,
    )

    return {
        "mobilenetv2": lambda image_size, class_count, weights, learning_rate, fine_tune_layers: build_application_model(
            name="mobilenetv2",
            application=MobileNetV2,
            preprocess_input=mobilenetv2_preprocess,
            image_size=image_size,
            class_count=class_count,
            weights=weights,
            learning_rate=learning_rate,
            fine_tune_layers=fine_tune_layers,
        ),
        "resnet50": lambda image_size, class_count, weights, learning_rate, fine_tune_layers: build_application_model(
            name="resnet50",
            application=ResNet50,
            preprocess_input=resnet50_preprocess,
            image_size=image_size,
            class_count=class_count,
            weights=weights,
            learning_rate=learning_rate,
            fine_tune_layers=fine_tune_layers,
        ),
        "efficientnetb0": lambda image_size, class_count, weights, learning_rate, fine_tune_layers: build_application_model(
            name="efficientnetb0",
            application=EfficientNetB0,
            preprocess_input=efficientnet_preprocess,
            image_size=image_size,
            class_count=class_count,
            weights=weights,
            learning_rate=learning_rate,
            fine_tune_layers=fine_tune_layers,
        ),
    }


def baseline_application(model_key: str):
    from tensorflow.keras.applications import EfficientNetB0, MobileNetV2, ResNet50
    from tensorflow.keras.applications.efficientnet import (
        preprocess_input as efficientnet_preprocess,
    )
    from tensorflow.keras.applications.mobilenet_v2 import (
        preprocess_input as mobilenetv2_preprocess,
    )
    from tensorflow.keras.applications.resnet50 import (
        preprocess_input as resnet50_preprocess,
    )

    return {
        "mobilenetv2": (MobileNetV2, mobilenetv2_preprocess),
        "resnet50": (ResNet50, resnet50_preprocess),
        "efficientnetb0": (EfficientNetB0, efficientnet_preprocess),
    }[model_key]


def display_name(model_key: str) -> str:
    return {
        "mobilenetv2": "MobileNetV2",
        "resnet50": "ResNet50",
        "efficientnetb0": "EfficientNetB0",
    }[model_key]


def summarize_metrics(model_name: str, metrics_path: Path) -> dict[str, object]:
    report = json.loads(metrics_path.read_text(encoding="utf-8"))
    test = report["test"]
    return {
        "model": model_name,
        "accuracy": test["accuracy"],
        "macroF1": test["macroF1"],
        "auc": test["roc"]["macroAuc"],
        "metricsPath": str(metrics_path),
    }


def maybe_include_proposed(metrics_path: Path) -> dict[str, object] | None:
    if not metrics_path.exists():
        return None
    return summarize_metrics("Proposed CocoaGuard CNN", metrics_path)


def maybe_include_existing_baseline(
    *,
    model_key: str,
    args: argparse.Namespace,
    class_order: tuple[str, ...],
) -> dict[str, object] | None:
    metrics_path = args.output_dir / f"{model_key}-cocoa-leaf-baseline.metrics.json"
    labels_path = args.output_dir / f"{model_key}-cocoa-leaf-baseline.labels.json"
    if not metrics_path.exists() or not labels_path.exists():
        return None

    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    expected_weights = "none" if args.weights == "none" else args.weights
    if labels.get("class_order") != list(class_order):
        return None
    if labels.get("image_size") != args.image_size:
        return None
    if labels.get("weights") != expected_weights:
        return None
    if labels.get("fine_tune_layers") != args.fine_tune_layers:
        return None
    if labels.get("training_mode", "end-to-end") != args.training_mode:
        return None

    return summarize_metrics(display_name(model_key), metrics_path)


def write_labels(
    *,
    output_path: Path,
    class_order: tuple[str, ...],
    image_size: int,
    class_weights: dict[int, float],
    dataset_warnings: list[str],
    architecture: str,
    weights: str | None,
    fine_tune_layers: int,
    training_mode: str,
) -> None:
    labels_path = output_path.with_suffix(".labels.json")
    labels_path.write_text(
        json.dumps(
            {
                "class_order": list(class_order),
                "rejection_class": INVALID_UPLOAD_CLASS_ID,
                "image_size": image_size,
                "class_weights": class_weight_summary(class_weights, class_order),
                "dataset_warnings": dataset_warnings,
                "architecture": architecture,
                "weights": weights or "none",
                "fine_tune_layers": fine_tune_layers,
                "training_mode": training_mode,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def train_baseline(
    *,
    model_key: str,
    args: argparse.Namespace,
    train_ds,
    val_ds,
    test_ds,
    train_records,
    validation_records,
    test_records,
    class_order: tuple[str, ...],
    class_weights: dict[int, float],
    dataset_warnings: list[str],
) -> dict[str, object]:
    import tensorflow as tf

    builders = baseline_builders()
    output_path = args.output_dir / f"{model_key}-cocoa-leaf-baseline.keras"
    metrics_path = args.output_dir / f"{model_key}-cocoa-leaf-baseline.metrics.json"
    matrix_path = args.output_dir / f"{model_key}-cocoa-leaf-baseline.confusion-matrix.csv"
    weights = None if args.weights == "none" else args.weights

    print(f"Training {display_name(model_key)} baseline")
    model = builders[model_key](
        args.image_size,
        len(class_order),
        weights,
        args.learning_rate,
        args.fine_tune_layers,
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

    output_path.parent.mkdir(parents=True, exist_ok=True)
    model.save(output_path)
    write_labels(
        output_path=output_path,
        class_order=class_order,
        image_size=args.image_size,
        class_weights=class_weights,
        dataset_warnings=dataset_warnings,
        architecture=display_name(model_key),
        weights=weights,
        fine_tune_layers=args.fine_tune_layers,
        training_mode=args.training_mode,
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
        rejection_class=INVALID_UPLOAD_CLASS_ID,
        metrics_output=metrics_path,
        confusion_matrix_output=matrix_path,
    )
    return summarize_metrics(display_name(model_key), metrics_path)


def make_feature_dataset(
    records,
    *,
    image_size: int,
    batch_size: int,
    preprocess_input,
):
    import tensorflow as tf

    dataset = make_dataset(
        records,
        image_size=image_size,
        batch_size=batch_size,
        shuffle=False,
        seed=0,
    )

    def preprocess(images, labels):
        return preprocess_input(images * 255.0)

    return dataset.map(preprocess, num_parallel_calls=tf.data.AUTOTUNE).prefetch(
        tf.data.AUTOTUNE,
    )


def labels_array(records) -> np.ndarray:
    return np.asarray([label for _, label in records], dtype=np.int32)


def build_feature_head(
    *,
    feature_count: int,
    class_count: int,
    learning_rate: float,
):
    import tensorflow as tf
    from tensorflow.keras import layers

    inputs = tf.keras.Input(shape=(feature_count,))
    x = layers.BatchNormalization()(inputs)
    x = layers.Dropout(0.35)(x)
    x = layers.Dense(256, activation="relu")(x)
    x = layers.Dropout(0.35)(x)
    outputs = layers.Dense(class_count, activation="softmax")(x)

    model = tf.keras.Model(inputs, outputs, name="cocoa_leaf_feature_head")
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


def build_feature_pipeline(
    *,
    name: str,
    base_model,
    preprocess_input,
    classifier,
    image_size: int,
    class_count: int,
    learning_rate: float,
):
    import tensorflow as tf
    from tensorflow.keras import layers

    inputs = tf.keras.Input(shape=(image_size, image_size, 3))
    x = layers.Rescaling(255.0)(inputs)
    x = layers.Lambda(preprocess_input, name=f"{name}_preprocess")(x)
    x = base_model(x, training=False)
    outputs = classifier(x, training=False)

    model = tf.keras.Model(inputs, outputs, name=f"cocoa_leaf_{name}_feature_baseline")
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


def train_feature_extraction_baseline(
    *,
    model_key: str,
    args: argparse.Namespace,
    test_ds,
    train_records,
    validation_records,
    test_records,
    class_order: tuple[str, ...],
    class_weights: dict[int, float],
    dataset_warnings: list[str],
) -> dict[str, object]:
    import tensorflow as tf

    output_path = args.output_dir / f"{model_key}-cocoa-leaf-baseline.keras"
    metrics_path = args.output_dir / f"{model_key}-cocoa-leaf-baseline.metrics.json"
    matrix_path = args.output_dir / f"{model_key}-cocoa-leaf-baseline.confusion-matrix.csv"
    weights = None if args.weights == "none" else args.weights
    application, preprocess_input = baseline_application(model_key)

    print(f"Extracting {display_name(model_key)} features")
    base_model = application(
        include_top=False,
        weights=weights,
        input_shape=(args.image_size, args.image_size, 3),
        pooling="avg",
    )
    base_model.trainable = False

    train_features = base_model.predict(
        make_feature_dataset(
            train_records,
            image_size=args.image_size,
            batch_size=args.batch_size,
            preprocess_input=preprocess_input,
        ),
        verbose=1,
    )
    validation_features = base_model.predict(
        make_feature_dataset(
            validation_records,
            image_size=args.image_size,
            batch_size=args.batch_size,
            preprocess_input=preprocess_input,
        ),
        verbose=1,
    )

    classifier = build_feature_head(
        feature_count=int(train_features.shape[1]),
        class_count=len(class_order),
        learning_rate=args.learning_rate,
    )
    if args.show_model_summary:
        classifier.summary()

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

    history = classifier.fit(
        train_features,
        labels_array(train_records),
        validation_data=(validation_features, labels_array(validation_records)),
        epochs=args.epochs,
        callbacks=callbacks,
        class_weight=class_weights or None,
        batch_size=args.batch_size,
    )

    model = build_feature_pipeline(
        name=model_key,
        base_model=base_model,
        preprocess_input=preprocess_input,
        classifier=classifier,
        image_size=args.image_size,
        class_count=len(class_order),
        learning_rate=args.learning_rate,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    model.save(output_path)
    write_labels(
        output_path=output_path,
        class_order=class_order,
        image_size=args.image_size,
        class_weights=class_weights,
        dataset_warnings=dataset_warnings,
        architecture=display_name(model_key),
        weights=weights,
        fine_tune_layers=args.fine_tune_layers,
        training_mode=args.training_mode,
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
        rejection_class=INVALID_UPLOAD_CLASS_ID,
        metrics_output=metrics_path,
        confusion_matrix_output=matrix_path,
    )
    return summarize_metrics(display_name(model_key), metrics_path)


def main() -> None:
    args = parse_args()
    class_order = tuple(TRAINING_CLASS_ORDER)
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
    )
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

    comparison: dict[str, object] = {
        "classOrder": list(class_order),
        "splitCounts": {
            "train": records_summary(train_records, class_order),
            "validation": records_summary(validation_records, class_order),
            "test": records_summary(test_records, class_order),
        },
        "weights": args.weights,
        "fineTuneLayers": args.fine_tune_layers,
        "trainingMode": args.training_mode,
        "datasetWarnings": dataset_warnings,
        "results": [],
    }

    trained_results: dict[str, dict[str, object]] = {}
    for model_key in args.models:
        if args.training_mode == "feature-extraction":
            trained_results[model_key] = train_feature_extraction_baseline(
                model_key=model_key,
                args=args,
                test_ds=test_ds,
                train_records=train_records,
                validation_records=validation_records,
                test_records=test_records,
                class_order=class_order,
                class_weights=class_weights,
                dataset_warnings=dataset_warnings,
            )
        else:
            trained_results[model_key] = train_baseline(
                model_key=model_key,
                args=args,
                train_ds=train_ds,
                val_ds=val_ds,
                test_ds=test_ds,
                train_records=train_records,
                validation_records=validation_records,
                test_records=test_records,
                class_order=class_order,
                class_weights=class_weights,
                dataset_warnings=dataset_warnings,
            )

    results: list[dict[str, object]] = []
    for model_key in ("mobilenetv2", "resnet50", "efficientnetb0"):
        if model_key in trained_results:
            results.append(trained_results[model_key])
            continue

        existing = maybe_include_existing_baseline(
            model_key=model_key,
            args=args,
            class_order=class_order,
        )
        if existing:
            results.append(existing)

    proposed = maybe_include_proposed(args.include_proposed)
    if proposed:
        results.append(proposed)

    comparison["results"] = results
    args.comparison_output.parent.mkdir(parents=True, exist_ok=True)
    args.comparison_output.write_text(
        json.dumps(comparison, indent=2),
        encoding="utf-8",
    )
    print(f"Saved baseline comparison to {args.comparison_output}")


if __name__ == "__main__":
    main()
