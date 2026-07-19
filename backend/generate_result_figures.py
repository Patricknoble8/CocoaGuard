from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render CocoaGuard training figures from an exported metrics report.",
    )
    parser.add_argument(
        "--metrics",
        type=Path,
        required=True,
        help="Path to the metrics JSON written by train_cnn.py.",
    )
    parser.add_argument(
        "--confusion-matrix",
        type=Path,
        default=None,
        help="Optional confusion matrix CSV. Defaults to the metrics file sibling.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory where figures will be written. Defaults to the metrics file folder.",
    )
    parser.add_argument(
        "--model",
        type=Path,
        default=None,
        help="Optional Keras model path for Grad-CAM generation.",
    )
    parser.add_argument(
        "--gradcam-image",
        type=Path,
        default=None,
        help="Optional input image to visualize with Grad-CAM.",
    )
    parser.add_argument(
        "--gradcam-layer",
        type=str,
        default=None,
        help="Optional convolution layer name to use for Grad-CAM.",
    )
    parser.add_argument(
        "--gradcam-class",
        type=int,
        default=None,
        help="Optional class index for Grad-CAM. Defaults to the predicted class.",
    )
    return parser.parse_args()


def load_metrics(metrics_path: Path) -> dict[str, object]:
    return json.loads(metrics_path.read_text(encoding="utf-8"))


def output_dir_for(metrics_path: Path, explicit: Path | None) -> Path:
    return explicit or metrics_path.parent


def render_training_curves(metrics: dict[str, object], output_dir: Path) -> list[Path]:
    history = metrics.get("trainingHistory", {})
    if not isinstance(history, dict) or not history:
        return []

    created: list[Path] = []
    epochs = np.arange(1, len(next(iter(history.values()))) + 1)

    accuracy_keys = [
        key
        for key in ("accuracy", "val_accuracy", "top2_accuracy", "val_top2_accuracy")
        if key in history
    ]
    if accuracy_keys:
        plt.figure(figsize=(9, 5))
        for key in accuracy_keys:
            plt.plot(epochs, history[key], label=key.replace("_", " ").title())
        plt.title("Training and Validation Accuracy")
        plt.xlabel("Epoch")
        plt.ylabel("Accuracy")
        plt.grid(alpha=0.25)
        plt.legend()
        accuracy_path = output_dir / "training_accuracy.png"
        plt.tight_layout()
        plt.savefig(accuracy_path, dpi=220)
        plt.close()
        created.append(accuracy_path)

    loss_keys = [key for key in ("loss", "val_loss") if key in history]
    if loss_keys:
        plt.figure(figsize=(9, 5))
        for key in loss_keys:
            plt.plot(epochs, history[key], label=key.replace("_", " ").title())
        plt.title("Training and Validation Loss")
        plt.xlabel("Epoch")
        plt.ylabel("Loss")
        plt.grid(alpha=0.25)
        plt.legend()
        loss_path = output_dir / "loss.png"
        plt.tight_layout()
        plt.savefig(loss_path, dpi=220)
        plt.close()
        created.append(loss_path)

    return created


def read_confusion_matrix(csv_path: Path) -> tuple[list[str], np.ndarray]:
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        rows = list(reader)

    if len(rows) < 2:
        raise ValueError(f"Confusion matrix file is empty: {csv_path}")

    class_order = rows[0][1:]
    matrix = np.array([[int(value) for value in row[1:]] for row in rows[1:]], dtype=np.int64)
    return class_order, matrix


def render_confusion_matrix(csv_path: Path, output_dir: Path) -> Path:
    class_order, matrix = read_confusion_matrix(csv_path)
    figure, axis = plt.subplots(figsize=(8, 7))
    image = axis.imshow(matrix, interpolation="nearest", cmap="Blues")
    figure.colorbar(image, ax=axis, fraction=0.046, pad=0.04)

    axis.set_xticks(range(len(class_order)))
    axis.set_yticks(range(len(class_order)))
    axis.set_xticklabels(class_order, rotation=30, ha="right")
    axis.set_yticklabels(class_order)
    axis.set_xlabel("Predicted label")
    axis.set_ylabel("Actual label")
    axis.set_title("Confusion Matrix")

    threshold = matrix.max() / 2 if matrix.size else 0
    for row_index in range(matrix.shape[0]):
        for col_index in range(matrix.shape[1]):
            axis.text(
                col_index,
                row_index,
                f"{matrix[row_index, col_index]}",
                ha="center",
                va="center",
                color="white" if matrix[row_index, col_index] > threshold else "black",
                fontsize=10,
            )

    cm_path = output_dir / "confusion_matrix.png"
    figure.tight_layout()
    figure.savefig(cm_path, dpi=220)
    plt.close(figure)
    return cm_path


def render_roc_curves(metrics: dict[str, object], output_dir: Path) -> Path | None:
    test_section = metrics.get("test", {})
    if not isinstance(test_section, dict):
        return None

    roc_bundle = test_section.get("roc")
    if not isinstance(roc_bundle, dict):
        return None

    roc_section = roc_bundle.get("perClass")
    if not isinstance(roc_section, dict) or not roc_section:
        return None

    figure, axis = plt.subplots(figsize=(8.5, 7))
    for class_id, payload in roc_section.items():
        if not isinstance(payload, dict):
            continue
        fpr = payload.get("fpr")
        tpr = payload.get("tpr")
        auc_value = payload.get("auc")
        if not isinstance(fpr, list) or not isinstance(tpr, list):
            continue
        label = f"{class_id} (AUC={auc_value:.3f})" if isinstance(auc_value, (int, float)) else class_id
        axis.plot(fpr, tpr, linewidth=2, label=label)

    macro_auc = roc_bundle.get("macroAuc")
    weighted_auc = roc_bundle.get("weightedAuc")
    axis.plot([0, 1], [0, 1], linestyle="--", color="gray", linewidth=1)
    axis.set_title(
        "ROC Curves"
        + (
            f" | macro AUC={macro_auc:.3f}, weighted AUC={weighted_auc:.3f}"
            if isinstance(macro_auc, (int, float)) and isinstance(weighted_auc, (int, float))
            else ""
        ),
    )
    axis.set_xlabel("False Positive Rate")
    axis.set_ylabel("True Positive Rate")
    axis.set_xlim(0, 1)
    axis.set_ylim(0, 1.02)
    axis.grid(alpha=0.25)
    axis.legend(loc="lower right")

    roc_path = output_dir / "roc_curve.png"
    figure.tight_layout()
    figure.savefig(roc_path, dpi=220)
    plt.close(figure)
    return roc_path


def find_last_conv_layer(model) -> str:
    import tensorflow as tf

    for layer in reversed(model.layers):
        if isinstance(layer, tf.keras.layers.Conv2D):
            return layer.name
    raise ValueError("No Conv2D layer found for Grad-CAM.")


def render_gradcam(
    *,
    model_path: Path,
    image_path: Path,
    output_dir: Path,
    layer_name: str | None,
    class_index: int | None,
) -> Path:
    import tensorflow as tf
    from PIL import Image, ImageOps

    model = tf.keras.models.load_model(model_path)
    target_layer_name = layer_name or find_last_conv_layer(model)

    input_shape = getattr(model, "input_shape", None)
    image_size = 224
    if isinstance(input_shape, tuple) and len(input_shape) >= 3 and isinstance(input_shape[1], int):
        image_size = input_shape[1]

    with Image.open(image_path) as raw_image:
        original_image = ImageOps.exif_transpose(raw_image).convert("RGB")
        resampling = getattr(Image, "Resampling", Image).BILINEAR
        resized_image = original_image.resize((image_size, image_size), resampling)
        image_array = np.asarray(resized_image, dtype=np.float32) / 255.0

    batch = np.expand_dims(image_array, axis=0)
    grad_model = tf.keras.Model(
        [model.inputs],
        [model.get_layer(target_layer_name).output, model.output],
    )

    with tf.GradientTape() as tape:
        conv_outputs, predictions = grad_model(batch)
        if class_index is None:
            class_index = int(tf.argmax(predictions[0]).numpy())
        loss = predictions[:, class_index]

    gradients = tape.gradient(loss, conv_outputs)
    pooled_gradients = tf.reduce_mean(gradients, axis=(0, 1, 2))
    conv_outputs = conv_outputs[0]
    heatmap = tf.reduce_sum(conv_outputs * pooled_gradients, axis=-1)
    heatmap = tf.maximum(heatmap, 0) / (tf.reduce_max(heatmap) + 1e-8)
    heatmap = heatmap.numpy()
    heatmap = np.uint8(255 * heatmap)

    heatmap_image = Image.fromarray(heatmap).resize(original_image.size, resampling)
    heatmap_array = np.asarray(heatmap_image, dtype=np.float32) / 255.0
    original_array = np.asarray(original_image, dtype=np.float32) / 255.0

    figure, axis = plt.subplots(figsize=(8, 8))
    axis.imshow(original_array)
    axis.imshow(heatmap_array, cmap="jet", alpha=0.42)
    axis.axis("off")
    axis.set_title(f"Grad-CAM: {image_path.name}")

    gradcam_path = output_dir / f"gradcam_{image_path.stem}.png"
    figure.tight_layout(pad=0)
    figure.savefig(gradcam_path, dpi=220, bbox_inches="tight", pad_inches=0)
    plt.close(figure)
    return gradcam_path


def main() -> None:
    args = parse_args()
    metrics = load_metrics(args.metrics)
    output_dir = output_dir_for(args.metrics, args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    created: list[Path] = []
    created.extend(render_training_curves(metrics, output_dir))

    confusion_matrix_path = args.confusion_matrix or args.metrics.with_suffix(".confusion-matrix.csv")
    if confusion_matrix_path.exists():
        created.append(render_confusion_matrix(confusion_matrix_path, output_dir))

    roc_path = render_roc_curves(metrics, output_dir)
    if roc_path is not None:
        created.append(roc_path)

    if args.model and args.gradcam_image:
        try:
            created.append(
                render_gradcam(
                    model_path=args.model,
                    image_path=args.gradcam_image,
                    output_dir=output_dir,
                    layer_name=args.gradcam_layer,
                    class_index=args.gradcam_class,
                )
            )
        except ModuleNotFoundError as exc:
            if exc.name == "tensorflow":
                print("Skipped Grad-CAM rendering because TensorFlow is not installed in this environment.")
            else:
                raise

    if created:
        for path in created:
            print(f"Saved figure to {path}")
    else:
        print("No figures were generated. Check that the metrics file includes training history and ROC data.")


if __name__ == "__main__":
    main()