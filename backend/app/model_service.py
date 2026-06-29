from __future__ import annotations

import threading
from dataclasses import dataclass
from io import BytesIO
import json
from typing import Any

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import Settings
from app.disease_catalog import (
    CLASS_ORDER,
    INVALID_UPLOAD_CLASS_ID,
    DiseaseInfo,
    get_disease_info,
    is_invalid_upload_class,
    is_supported_disease_class,
)


class ModelLoadError(RuntimeError):
    """Raised when the configured CNN model cannot be loaded."""


class ImageValidationError(ValueError):
    """Raised when an uploaded file is not a usable image."""


class NonCocoaLeafImageError(ImageValidationError):
    """Raised when the image is valid but not a cocoa leaf scan."""


@dataclass(frozen=True)
class CnnPrediction:
    disease_info: DiseaseInfo
    confidence: float
    probabilities: list[float]


class CnnModelService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._model: Any | None = None
        self._class_order: tuple[str, ...] | None = None
        self._lock = threading.Lock()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def load_model(self) -> Any:
        if self._model is not None:
            return self._model

        with self._lock:
            if self._model is not None:
                return self._model

            if not self.settings.model_path.exists():
                raise ModelLoadError(
                    "CNN model is not installed yet. Train the CNN with the "
                    "KaraAgroAI Cocoa Dataset or copy "
                    "cnn-cocoa-leaf-v1.keras into backend/models."
                )

            try:
                import tensorflow as tf
            except ImportError as exc:
                raise ModelLoadError(
                    "TensorFlow is not installed. Install backend requirements "
                    "before starting inference."
                ) from exc

            self._model = tf.keras.models.load_model(self.settings.model_path)
            self._class_order = self._load_class_order()
            return self._model

    def predict(self, image_bytes: bytes) -> CnnPrediction:
        model = self.load_model()
        class_order = self._class_order or self._load_class_order()
        image = self._open_image(image_bytes)
        self._validate_cocoa_leaf_scan(image)
        tensor = self._preprocess_image(image, self._model_image_size(model))
        raw_prediction = model.predict(tensor, verbose=0)
        probabilities = self._to_probabilities(raw_prediction, class_order)
        class_index = int(np.argmax(probabilities))
        top_probability = float(probabilities[class_index])
        class_id = class_order[class_index]

        if is_invalid_upload_class(class_id):
            raise NonCocoaLeafImageError(
                "This upload looks like a non-leaf image. Please upload a "
                "close-up photo of a single cocoa leaf; cocoa pods, stems, "
                "branches, people, screenshots, other plants, blurry photos, "
                "and wide farm photos are not analyzed or saved."
            )

        if not is_supported_disease_class(class_id):
            raise ModelLoadError(
                f"CNN model returned unsupported class {class_id!r}. "
                f"Supported prediction classes are: {', '.join(CLASS_ORDER)} "
                f"plus rejection class {INVALID_UPLOAD_CLASS_ID}."
            )

        disease_info = get_disease_info(class_id)
        self._validate_prediction_confidence(disease_info, top_probability)
        confidence = round(top_probability * 100, 2)

        return CnnPrediction(
            disease_info=disease_info,
            confidence=confidence,
            probabilities=[round(float(value), 6) for value in probabilities],
        )

    def _load_class_order(self) -> tuple[str, ...]:
        labels_path = self.settings.model_path.with_suffix(".labels.json")
        if not labels_path.exists():
            return tuple(CLASS_ORDER)

        try:
            payload = json.loads(labels_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ModelLoadError(
                f"Could not read CNN labels metadata at {labels_path}."
            ) from exc

        raw_class_order = payload.get("class_order")
        if not isinstance(raw_class_order, list) or not raw_class_order:
            raise ModelLoadError(
                f"CNN labels metadata at {labels_path} must include class_order."
            )

        class_order = tuple(str(class_id) for class_id in raw_class_order)
        unsupported = [
            class_id
            for class_id in class_order
            if not is_supported_disease_class(class_id)
            and not is_invalid_upload_class(class_id)
        ]
        if unsupported:
            raise ModelLoadError(
                "CNN labels metadata contains unsupported classes: "
                f"{', '.join(unsupported)}."
            )
        return class_order

    def _model_image_size(self, model: Any) -> int:
        input_shape = getattr(model, "input_shape", None)
        if (
            isinstance(input_shape, tuple)
            and len(input_shape) >= 3
            and isinstance(input_shape[1], int)
        ):
            return input_shape[1]
        return self.settings.image_size

    def _open_image(self, image_bytes: bytes) -> Image.Image:
        try:
            image = Image.open(BytesIO(image_bytes))
            return ImageOps.exif_transpose(image).convert("RGB")
        except (UnidentifiedImageError, OSError) as exc:
            raise ImageValidationError("Upload a valid JPEG, PNG, or WebP image.") from exc

    def _preprocess_image(self, image: Image.Image, image_size: int) -> np.ndarray:
        resampling = getattr(Image, "Resampling", Image).BILINEAR
        image = image.resize(
            (image_size, image_size),
            resampling,
        )
        array = np.asarray(image, dtype=np.float32) / 255.0
        return np.expand_dims(array, axis=0)

    def _validate_cocoa_leaf_scan(self, image: Image.Image) -> None:
        quality = self._leaf_scan_quality(image)
        if (
            quality["score"] < self.settings.min_cocoa_leaf_score
            or quality["coverage"] < self.settings.min_cocoa_leaf_coverage
            or quality["centerCoverage"]
            < self.settings.min_cocoa_leaf_center_coverage
            or quality["greenCoverage"]
            < self.settings.min_cocoa_green_leaf_coverage
            or quality["dominantLeafRatio"]
            < self.settings.min_dominant_leaf_ratio
            or quality["largeLeafComponentCount"]
            > self.settings.max_leaf_component_count
            or quality["primaryLeafRatio"] < self.settings.min_primary_leaf_ratio
            or quality["primaryLeafCoverage"]
            < self.settings.min_primary_leaf_coverage
            or quality["primaryLeafElongation"]
            < self.settings.min_cocoa_leaf_elongation
            or quality["primaryLeafElongation"]
            > self.settings.max_cocoa_leaf_elongation
            or quality["primaryLeafFillRatio"]
            < self.settings.min_primary_leaf_fill_ratio
            or quality["primaryLeafEdgeComplexity"]
            > self.settings.max_primary_leaf_edge_complexity
            or quality["screenshotScore"] >= 0.55
        ):
            raise NonCocoaLeafImageError(
                "This image does not look like a close-up cocoa leaf scan. "
                "Please upload a clear photo where one elongated cocoa leaf "
                "dominates the frame; portraits, objects, screenshots, broad "
                "or serrated non-cocoa leaves, plant clusters, and non-leaf "
                "images are not analyzed or saved."
            )

    def _leaf_scan_quality(self, image: Image.Image) -> dict[str, float]:
        original_width, original_height = image.size
        resampling = getattr(Image, "Resampling", Image).BILINEAR
        sample = image.resize((160, 160), resampling)
        rgb = np.asarray(sample, dtype=np.float32) / 255.0
        red = rgb[:, :, 0]
        green = rgb[:, :, 1]
        blue = rgb[:, :, 2]

        max_channel = np.max(rgb, axis=2)
        min_channel = np.min(rgb, axis=2)
        chroma = max_channel - min_channel
        saturation = chroma / np.maximum(max_channel, 1e-6)

        hue = np.zeros_like(max_channel)
        red_is_max = max_channel == red
        green_is_max = max_channel == green
        blue_is_max = max_channel == blue
        hue[red_is_max] = ((green - blue) / np.maximum(chroma, 1e-6))[red_is_max] % 6
        hue[green_is_max] = ((blue - red) / np.maximum(chroma, 1e-6))[green_is_max] + 2
        hue[blue_is_max] = ((red - green) / np.maximum(chroma, 1e-6))[blue_is_max] + 4
        hue *= 60

        green_leaf = (
            (hue >= 50)
            & (hue <= 160)
            & (saturation >= 0.22)
            & (green >= 0.20)
            & (green >= red * 1.03)
            & (green >= blue * 1.08)
        )
        yellow_or_brown_leaf = (
            (hue >= 22)
            & (hue < 52)
            & (saturation >= 0.20)
            & (red >= 0.16)
            & (green >= 0.13)
            & (red >= blue * 1.12)
            & (green >= blue * 1.02)
        )

        brown_leaf_near_green = yellow_or_brown_leaf & self._dilate_mask(
            green_leaf,
            iterations=3,
        )
        leaf_mask = green_leaf | brown_leaf_near_green
        coverage = float(np.mean(leaf_mask))

        height, width = leaf_mask.shape
        y0, y1 = int(height * 0.22), int(height * 0.78)
        x0, x1 = int(width * 0.22), int(width * 0.78)
        center_coverage = float(np.mean(leaf_mask[y0:y1, x0:x1]))

        column_coverage = float(np.mean(np.any(leaf_mask, axis=0)))
        row_coverage = float(np.mean(np.any(leaf_mask, axis=1)))
        spatial_spread = min(column_coverage, row_coverage)
        natural_green_balance = float(
            np.mean(green[leaf_mask] - np.maximum(red[leaf_mask], blue[leaf_mask]))
            if np.any(leaf_mask)
            else 0.0
        )
        brightness = max_channel
        top_dark_ratio = float(np.mean(brightness[:16, :] < 0.22))
        bottom_dark_ratio = float(np.mean(brightness[-24:, :] < 0.22))
        white_text_like = (
            (brightness > 0.72)
            & (saturation < 0.25)
            & (np.abs(red - green) < 0.16)
            & (np.abs(green - blue) < 0.16)
        )
        lower_white_text_ratio = float(np.mean(white_text_like[56:, :]))
        portrait_layout = original_height / max(original_width, 1) >= 1.45
        screenshot_score = 0.0
        if portrait_layout:
            screenshot_score = (
                (0.45 * ((top_dark_ratio + bottom_dark_ratio) / 2))
                + (0.35 * min(lower_white_text_ratio / 0.035, 1.0))
                + (0.20 if coverage < 0.70 else 0.0)
            )

        score = (
            (coverage * 0.42)
            + (center_coverage * 0.34)
            + (spatial_spread * 0.16)
            + (max(natural_green_balance, 0.0) * 0.08)
        )
        component_quality = self._leaf_component_quality(leaf_mask)
        shape_quality = self._cocoa_leaf_shape_quality(leaf_mask)

        return {
            "score": float(score),
            "coverage": coverage,
            "centerCoverage": center_coverage,
            "greenCoverage": float(np.mean(green_leaf)),
            "dominantLeafRatio": component_quality["dominantLeafRatio"],
            "largeLeafComponentCount": component_quality["largeLeafComponentCount"],
            "primaryLeafRatio": shape_quality["primaryLeafRatio"],
            "primaryLeafCoverage": shape_quality["primaryLeafCoverage"],
            "primaryLeafElongation": shape_quality["primaryLeafElongation"],
            "primaryLeafFillRatio": shape_quality["primaryLeafFillRatio"],
            "primaryLeafEdgeComplexity": shape_quality[
                "primaryLeafEdgeComplexity"
            ],
            "screenshotScore": float(screenshot_score),
        }

    def _leaf_component_quality(self, leaf_mask: np.ndarray) -> dict[str, float]:
        connected_mask = self._dilate_mask(leaf_mask, iterations=2)
        min_component_pixels = max(16, int(connected_mask.size * 0.012))
        components = self._connected_components(connected_mask, min_component_pixels)
        component_sizes = [int(component["size"]) for component in components]

        connected_leaf_pixels = int(np.count_nonzero(connected_mask))
        largest_component = max(component_sizes, default=0)
        dominant_leaf_ratio = largest_component / max(connected_leaf_pixels, 1)

        return {
            "dominantLeafRatio": float(dominant_leaf_ratio),
            "largeLeafComponentCount": float(len(component_sizes)),
        }

    def _cocoa_leaf_shape_quality(self, leaf_mask: np.ndarray) -> dict[str, float]:
        shape_mask = self._dilate_mask(leaf_mask, iterations=1)
        min_component_pixels = max(20, int(shape_mask.size * 0.01))
        components = self._connected_components(shape_mask, min_component_pixels)
        total_leaf_pixels = int(np.count_nonzero(shape_mask))

        if not components or total_leaf_pixels == 0:
            return {
                "primaryLeafRatio": 0.0,
                "primaryLeafCoverage": 0.0,
                "primaryLeafElongation": 0.0,
                "primaryLeafFillRatio": 0.0,
                "primaryLeafEdgeComplexity": float("inf"),
            }

        primary = max(components, key=lambda component: int(component["size"]))
        size = int(primary["size"])
        min_y = int(primary["min_y"])
        max_y = int(primary["max_y"])
        min_x = int(primary["min_x"])
        max_x = int(primary["max_x"])
        bbox_area = max((max_y - min_y + 1) * (max_x - min_x + 1), 1)

        ys = np.asarray(primary["ys"], dtype=np.float32)
        xs = np.asarray(primary["xs"], dtype=np.float32)
        coords = np.column_stack((xs, ys))
        centered = coords - np.mean(coords, axis=0)
        covariance = (centered.T @ centered) / max(len(coords) - 1, 1)
        eigenvalues = np.linalg.eigvalsh(covariance)
        major_variance = float(max(eigenvalues))
        minor_variance = float(max(min(eigenvalues), 1e-6))
        elongation = float(np.sqrt(major_variance / minor_variance))

        primary_mask = np.zeros_like(shape_mask, dtype=bool)
        primary_mask[
            np.asarray(primary["ys"], dtype=np.intp),
            np.asarray(primary["xs"], dtype=np.intp),
        ] = True
        perimeter = self._mask_perimeter(primary_mask)
        edge_complexity = perimeter / max(float(np.sqrt(size)), 1.0)

        return {
            "primaryLeafRatio": float(size / max(total_leaf_pixels, 1)),
            "primaryLeafCoverage": float(size / shape_mask.size),
            "primaryLeafElongation": elongation,
            "primaryLeafFillRatio": float(size / bbox_area),
            "primaryLeafEdgeComplexity": float(edge_complexity),
        }

    def _connected_components(
        self,
        mask: np.ndarray,
        min_component_pixels: int,
    ) -> list[dict[str, object]]:
        height, width = mask.shape
        connected_mask = np.asarray(mask, dtype=bool)
        visited = np.zeros_like(connected_mask, dtype=bool)
        components: list[dict[str, object]] = []

        for start_y in range(height):
            for start_x in range(width):
                if visited[start_y, start_x] or not connected_mask[start_y, start_x]:
                    continue

                ys: list[int] = []
                xs: list[int] = []
                stack = [(start_y, start_x)]
                visited[start_y, start_x] = True

                while stack:
                    y, x = stack.pop()
                    ys.append(y)
                    xs.append(x)

                    for next_y in range(max(0, y - 1), min(height, y + 2)):
                        for next_x in range(max(0, x - 1), min(width, x + 2)):
                            if (
                                visited[next_y, next_x]
                                or not connected_mask[next_y, next_x]
                            ):
                                continue
                            visited[next_y, next_x] = True
                            stack.append((next_y, next_x))

                size = len(ys)
                if size >= min_component_pixels:
                    components.append(
                        {
                            "size": size,
                            "ys": ys,
                            "xs": xs,
                            "min_y": min(ys),
                            "max_y": max(ys),
                            "min_x": min(xs),
                            "max_x": max(xs),
                        },
                    )

        return components

    def _mask_perimeter(self, mask: np.ndarray) -> float:
        component_mask = np.asarray(mask, dtype=bool)
        height, width = component_mask.shape
        padded = np.pad(component_mask, 1, mode="constant", constant_values=False)
        center = padded[1 : height + 1, 1 : width + 1]
        neighbors = (
            padded[:height, 1 : width + 1],
            padded[2 : height + 2, 1 : width + 1],
            padded[1 : height + 1, :width],
            padded[1 : height + 1, 2 : width + 2],
        )
        exposed_edges = sum(np.count_nonzero(center & ~neighbor) for neighbor in neighbors)
        return float(exposed_edges)

    def _dilate_mask(self, mask: np.ndarray, iterations: int) -> np.ndarray:
        dilated = np.asarray(mask, dtype=bool)
        for _ in range(iterations):
            height, width = dilated.shape
            padded = np.pad(dilated, 1, mode="constant", constant_values=False)
            neighbors = [
                padded[y : y + height, x : x + width]
                for y in range(3)
                for x in range(3)
            ]
            dilated = np.logical_or.reduce(neighbors)
        return dilated

    def _validate_prediction_confidence(
        self,
        disease_info: DiseaseInfo,
        probability: float,
    ) -> None:
        min_probability = self.settings.min_prediction_confidence
        if disease_info.diseaseId == "healthy":
            min_probability = max(
                min_probability,
                self.settings.min_healthy_prediction_confidence,
            )

        if probability >= min_probability:
            return

        raise NonCocoaLeafImageError(
            "The CNN could not confidently match this upload to a supported "
            "cocoa leaf class. Please upload a close-up photo of a single cocoa "
            "leaf; cocoa pods, stems, wide canopy photos, and other objects are "
            "not analyzed or saved."
        )

    def _to_probabilities(
        self,
        raw_prediction: Any,
        class_order: tuple[str, ...],
    ) -> np.ndarray:
        values = np.asarray(raw_prediction, dtype=np.float32).squeeze()
        if values.ndim != 1:
            raise ModelLoadError(
                "CNN model output must be a one-dimensional class vector."
            )
        if values.shape[0] != len(class_order):
            raise ModelLoadError(
                "CNN model output class count does not match "
                f"{len(class_order)} expected classes from labels metadata."
            )

        total = float(values.sum())
        values_are_probabilities = (
            np.all(values >= 0)
            and np.all(values <= 1)
            and 0.98 <= total <= 1.02
        )
        if values_are_probabilities:
            return values

        shifted = values - np.max(values)
        exp_values = np.exp(shifted)
        return exp_values / np.sum(exp_values)
