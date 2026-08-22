from __future__ import annotations

import threading
from dataclasses import dataclass
from io import BytesIO
import json
from typing import Any
from datetime import datetime
import logging

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import Settings, BACKEND_ROOT
from app.disease_catalog import (
    CLASS_ORDER,
    INVALID_UPLOAD_CLASS_ID,
    DiseaseInfo,
    get_disease_info,
    is_invalid_upload_class,
    is_supported_disease_class,
)


CASSAVA_GATE_CLASS_ORDER = (
    "cbb",
    "cbsd",
    "cgm",
    "cmd",
    "healthy",
    "unknown",
)
SPECIES_GATE_CLASS_ORDER = ("cocoa", "not_cocoa")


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
        self._cassava_gate: Any | None = None
        self._cassava_gate_lock = threading.Lock()
        self._species_gate: Any | None = None
        self._species_gate_head: tuple[np.ndarray, np.ndarray] | None = None
        self._species_gate_lock = threading.Lock()
        self._species_classifier: Any | None = None
        self._species_classifier_lock = threading.Lock()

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
        quality = self._validate_cocoa_leaf_scan(image)
        self._validate_cocoa_species(image, model)
        self._validate_not_cassava(image)
        tensor = self._preprocess_image(image, self._model_image_size(model))
        raw_prediction = model.predict(tensor, verbose=0)
        probabilities = self._to_probabilities(raw_prediction, class_order)
        class_index = int(np.argmax(probabilities))
        top_probability = float(probabilities[class_index])
        class_id = class_order[class_index]
        # Basic class sanity checks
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

        # Run visual evidence and confidence validators — if they reject the
        # upload and verbose debugging is enabled, attach predicted class and
        # probability vectors to the error to aid investigation.
        try:
            self._validate_class_specific_visual_evidence(disease_info, quality)
            self._validate_prediction_confidence(disease_info, top_probability)
        except NonCocoaLeafImageError as exc:
            if getattr(self.settings, "debug_prediction_verbose", False):
                probs_list = [float(p) for p in probabilities.tolist()]
                debug_msg = (
                    f"{str(exc)}\nDEBUG: predicted_class={class_id} "
                    f"predicted_confidence={top_probability:.6f} probabilities={probs_list}"
                )
                # attempt to save the rejected upload + metadata for later curation
                try:
                    self._save_rejected_upload(
                        image_bytes,
                        {
                            "predicted_class": class_id,
                            "predicted_confidence": top_probability,
                            "probabilities": probs_list,
                            "reason": str(exc),
                        },
                    )
                except Exception:
                    logging.exception("Failed to save rejected upload for debugging")

                raise NonCocoaLeafImageError(debug_msg) from exc
            raise
        confidence = round(top_probability * 100, 2)

        return CnnPrediction(
            disease_info=disease_info,
            confidence=confidence,
            probabilities=[round(float(value), 6) for value in probabilities],
        )

    def _validate_cocoa_species(self, image: Image.Image, cocoa_model: Any) -> None:
        if not getattr(self.settings, "species_gate_enabled", False):
            return

        tensor = self._preprocess_image(image, self._model_image_size(cocoa_model))
        species_classifier = self._load_species_classifier()
        if species_classifier is not None:
            probabilities = self._to_probabilities(
                species_classifier(tensor, training=False),
                SPECIES_GATE_CLASS_ORDER,
            )
            self._reject_if_not_cocoa(float(probabilities[1]))
            return

        components = self._load_species_gate(cocoa_model)
        if components is None:
            return
        feature_model, kernel, bias = components
        features = np.asarray(feature_model(tensor), dtype=np.float32).reshape(1, -1)
        if features.shape[1] != kernel.shape[0]:
            raise ModelLoadError(
                "Cocoa species gate feature size does not match its trained head."
            )

        logits = features @ kernel + bias
        logits -= np.max(logits, axis=1, keepdims=True)
        probabilities = np.exp(logits)
        probabilities /= probabilities.sum(axis=1, keepdims=True)
        self._reject_if_not_cocoa(float(probabilities[0, 1]))

    def _reject_if_not_cocoa(self, not_cocoa_probability: float) -> None:
        if not_cocoa_probability >= getattr(
            self.settings,
            "min_not_cocoa_species_confidence",
            0.75,
        ):
            raise NonCocoaLeafImageError(
                "This image does not appear to be a cocoa leaf. Only cocoa "
                "healthy, anthracnose, and CSSVD leaf scans are analyzed or saved."
            )

    def _load_species_classifier(self) -> Any | None:
        if self._species_classifier is not None:
            return self._species_classifier
        model_path = getattr(self.settings, "species_gate_model_path", None)
        if model_path is None or not model_path.exists():
            return None

        with self._species_classifier_lock:
            if self._species_classifier is not None:
                return self._species_classifier
            try:
                import tensorflow as tf

                self._species_classifier = tf.keras.models.load_model(
                    model_path,
                    compile=False,
                )
            except (ImportError, OSError, ValueError) as exc:
                raise ModelLoadError(
                    f"Could not load cocoa species gate model at {model_path}."
                ) from exc
            return self._species_classifier

    def _load_species_gate(
        self,
        cocoa_model: Any,
    ) -> tuple[Any, np.ndarray, np.ndarray] | None:
        if self._species_gate is not None and self._species_gate_head is not None:
            kernel, bias = self._species_gate_head
            return self._species_gate, kernel, bias

        head_path = getattr(self.settings, "species_gate_head_path", None)
        if head_path is None or not head_path.exists():
            return None

        with self._species_gate_lock:
            if self._species_gate is not None and self._species_gate_head is not None:
                kernel, bias = self._species_gate_head
                return self._species_gate, kernel, bias

            try:
                with np.load(head_path, allow_pickle=False) as payload:
                    class_order = tuple(str(value) for value in payload["class_order"])
                    kernel = np.asarray(payload["kernel"], dtype=np.float32)
                    bias = np.asarray(payload["bias"], dtype=np.float32)
                    feature_layer_name = str(payload["feature_layer"][0])
            except (KeyError, OSError, ValueError, IndexError) as exc:
                raise ModelLoadError(
                    f"Could not read cocoa species gate head at {head_path}."
                ) from exc

            if class_order != SPECIES_GATE_CLASS_ORDER:
                raise ModelLoadError(
                    "Cocoa species gate class order must be cocoa, not_cocoa."
                )
            if kernel.ndim != 2 or kernel.shape[1] != len(SPECIES_GATE_CLASS_ORDER):
                raise ModelLoadError("Cocoa species gate has an invalid weight matrix.")
            if bias.shape != (len(SPECIES_GATE_CLASS_ORDER),):
                raise ModelLoadError("Cocoa species gate has an invalid bias vector.")
            if feature_layer_name != getattr(
                self.settings,
                "species_gate_feature_layer",
                "",
            ):
                raise ModelLoadError(
                    "Cocoa species gate was trained with a different feature layer."
                )

            try:
                import tensorflow as tf
                feature_layer = cocoa_model.get_layer(feature_layer_name)
            except (ImportError, ValueError) as exc:
                raise ModelLoadError(
                    "Cocoa species gate feature layer is unavailable in the cocoa CNN."
                ) from exc

            self._species_gate = tf.keras.Model(cocoa_model.input, feature_layer.output)
            self._species_gate_head = (kernel, bias)
            return self._species_gate, kernel, bias

    def _validate_not_cassava(self, image: Image.Image) -> None:
        if not getattr(self.settings, "cassava_gate_enabled", False):
            return

        cassava_gate = self._load_cassava_gate()
        tensor = self._preprocess_image(image, 224)
        raw_probabilities = cassava_gate(tensor)
        probabilities = self._to_probabilities(
            raw_probabilities,
            CASSAVA_GATE_CLASS_ORDER,
        )
        class_index = int(np.argmax(probabilities))
        confidence = float(probabilities[class_index])
        class_id = CASSAVA_GATE_CLASS_ORDER[class_index]

        looks_like_cassava = (
            class_id != "unknown"
            and confidence >= self.settings.min_cassava_gate_confidence
        )
        if looks_like_cassava:
            raise NonCocoaLeafImageError(
                "This upload appears to be a cassava leaf, not a cocoa leaf. "
                "Only cocoa healthy, anthracnose, and CSSVD leaf scans are "
                "analyzed or saved."
            )

    def _load_cassava_gate(self) -> Any:
        if self._cassava_gate is not None:
            return self._cassava_gate

        with self._cassava_gate_lock:
            if self._cassava_gate is not None:
                return self._cassava_gate

            try:
                import tensorflow_hub as hub
            except ImportError as exc:
                raise ModelLoadError(
                    "The cassava species gate is not installed. Install "
                    "tensorflow-hub from backend/requirements.txt."
                ) from exc

            try:
                self._cassava_gate = hub.KerasLayer(
                    self.settings.cassava_gate_model_url,
                    trainable=False,
                )
            except (ValueError, OSError, RuntimeError) as exc:
                # If the remote TF-Hub artifact is incompatible or can't be
                # loaded, fall back to a safe no-op classifier rather than
                # failing startup. This prevents the whole API from crashing
                # in development when TF-Hub artifacts are unavailable or in
                # an unexpected format on Windows (common with some hub URLs).
                import logging

                logging.warning(
                    "Failed to load cassava gate from %s: %s. "
                    "Falling back to a permissive no-op cassava classifier. "
                    "Set COCOA_CASSAVA_GATE_ENABLED=false to disable the gate.",
                    self.settings.cassava_gate_model_url,
                    exc,
                )

                # Return a deterministic 'unknown' classifier so cassava
                # rejection never triggers. Shape: (1, len(CASSAVA_GATE_CLASS_ORDER)).
                def _noop_classifier(tensor: Any) -> Any:
                    import numpy as _np

                    batch = _np.zeros((1, len(CASSAVA_GATE_CLASS_ORDER)), dtype=_np.float32)
                    batch[0, -1] = 1.0
                    return batch

                self._cassava_gate = _noop_classifier
                return self._cassava_gate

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

    def _validate_cocoa_leaf_scan(self, image: Image.Image) -> dict[str, float]:
        quality = self._leaf_scan_quality(image)
        if self._is_obvious_non_leaf_upload(quality):
            raise NonCocoaLeafImageError(
                "This image does not look like a close-up cocoa leaf scan. "
                "Please upload a clear photo of a cocoa leaf; portraits, "
                "objects, screenshots, and non-leaf images are not analyzed or "
                "saved."
            )
        return quality

    def _is_obvious_non_leaf_upload(self, quality: dict[str, float]) -> bool:
        if self._looks_like_watermarked_stock_image(quality):
            return True

        if not self._has_minimum_leaf_signal(quality):
            return True

        if self._looks_like_cocoa_pod_or_object(quality):
            return True

        if self._looks_like_non_cocoa_leaf_shape(quality):
            return True

        if quality["screenshotScore"] < 0.55:
            return False

        return not self._has_strong_leaf_signal(quality)

    def _looks_like_watermarked_stock_image(self, quality: dict[str, float]) -> bool:
        """Reject stock-image strips/logos that are not valid field scans."""
        return (
            quality["watermarkWhiteRowCoverage"] >= 0.55
            and quality["bottomDarkRatio"] >= 0.15
        )

    def _has_minimum_leaf_signal(self, quality: dict[str, float]) -> bool:
        min_leaf_coverage = min(self.settings.min_cocoa_leaf_coverage, 0.04)
        min_green_coverage = min(self.settings.min_cocoa_green_leaf_coverage, 0.02)
        min_center_coverage = min(self.settings.min_cocoa_leaf_center_coverage, 0.015)
        min_primary_coverage = min(self.settings.min_primary_leaf_coverage, 0.012)
        min_leaf_score = min(self.settings.min_cocoa_leaf_score, 0.04)

        has_leaf_color = (
            quality["coverage"] >= min_leaf_coverage
            and quality["greenCoverage"] >= min_green_coverage
        )
        has_leaf_position = (
            quality["centerCoverage"] >= min_center_coverage
            or quality["primaryLeafCoverage"] >= min_primary_coverage
        )

        return (
            has_leaf_color
            and has_leaf_position
            and quality["score"] >= min_leaf_score
        )

    def _has_strong_leaf_signal(self, quality: dict[str, float]) -> bool:
        min_leaf_coverage = min(self.settings.min_cocoa_leaf_coverage, 0.20)
        min_green_coverage = min(self.settings.min_cocoa_green_leaf_coverage, 0.18)
        min_center_coverage = min(self.settings.min_cocoa_leaf_center_coverage, 0.12)
        min_primary_coverage = min(self.settings.min_primary_leaf_coverage, 0.18)
        min_leaf_score = min(self.settings.min_cocoa_leaf_score, 0.30)
        min_dominant_ratio = min(self.settings.min_dominant_leaf_ratio, 0.60)

        has_leaf_color = (
            quality["coverage"] >= min_leaf_coverage
            and quality["greenCoverage"] >= min_green_coverage
        )
        has_leaf_position = (
            quality["centerCoverage"] >= min_center_coverage
            or quality["primaryLeafCoverage"] >= min_primary_coverage
        )
        has_leaf_structure = (
            quality["score"] >= min_leaf_score
            and quality["dominantLeafRatio"] >= min_dominant_ratio
        )

        return has_leaf_color and has_leaf_position and has_leaf_structure

    def _looks_like_cocoa_pod_or_object(self, quality: dict[str, float]) -> bool:
        prominent_warm_object = (
            quality["warmObjectCenterCoverage"] >= 0.45
            and quality["warmObjectLargestComponentCoverage"] >= 0.16
        )
        leafy_background = quality["greenCoverage"] >= 0.30
        return prominent_warm_object and leafy_background

    def _looks_like_non_cocoa_leaf_shape(self, quality: dict[str, float]) -> bool:
        too_many_leaf_parts = (
            quality["largeLeafComponentCount"]
            > self.settings.max_leaf_component_count + 2
            and quality["dominantLeafRatio"] < 0.80
            and quality["primaryLeafCoverage"] < self.settings.min_primary_leaf_coverage
            and quality["greenCoverage"] >= min(
                self.settings.min_cocoa_green_leaf_coverage,
                0.18,
            )
        )
        if too_many_leaf_parts:
            return True

        long_narrow_blade = (
            quality["primaryLeafCoverage"] >= 0.20
            and quality["centerCoverage"] >= 0.30
            and quality["greenCoverage"] >= 0.25
            and quality["primaryLeafElongation"] >= 2.70
            and quality["primaryLeafFillRatio"] >= 0.45
        )
        if long_narrow_blade:
            return True

        bright_monocot_blade = (
            quality["brightBladeCoverage"] >= 0.20
            and quality["brightBladeCenterCoverage"] >= 0.25
            and quality["brightBladeElongation"] >= 2.40
            and quality["brightBladeFillRatio"] >= 0.35
        )
        if bright_monocot_blade:
            return True

        field_monocot_cluster = (
            quality["primaryLeafCoverage"] >= 0.85
            and quality["greenCoverage"] >= 0.55
            and 0.25 <= quality["brightBladeCoverage"] <= 0.78
            and quality["brightBladeElongation"] >= 1.25
            and quality["brightBladeFillRatio"] >= 0.45
            and quality["primaryLeafEdgeComplexity"] >= 8.0
        )
        if field_monocot_cluster:
            return True

        wide_crop_field = (
            quality["topSkyCoverage"] >= 0.65
            and quality["greenCoverage"] >= 0.25
            and 0.20 <= quality["primaryLeafCoverage"] <= 0.70
            and quality["brightBladeCoverage"] >= 0.15
            and quality["brightBladeCenterCoverage"] < 0.25
            and quality["primaryLeafEdgeComplexity"] >= 8.0
        )
        if wide_crop_field:
            return True

        return False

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
        warm_object = (
            (hue >= 12)
            & (hue <= 48)
            & (saturation >= 0.28)
            & (red >= 0.22)
            & (red >= green * 0.92)
            & (red >= blue * 1.18)
        )

        brown_leaf_near_green = yellow_or_brown_leaf & self._dilate_mask(
            green_leaf,
            iterations=3,
        )
        leaf_mask = green_leaf | brown_leaf_near_green
        bright_blade_mask = green_leaf & (green >= 0.38) & (max_channel >= 0.42)
        coverage = float(np.mean(leaf_mask))

        height, width = leaf_mask.shape
        y0, y1 = int(height * 0.22), int(height * 0.78)
        x0, x1 = int(width * 0.22), int(width * 0.78)
        center_coverage = float(np.mean(leaf_mask[y0:y1, x0:x1]))
        warm_object_center_coverage = float(np.mean(warm_object[y0:y1, x0:x1]))
        warm_object_largest_component = self._largest_component_coverage(
            warm_object,
            dilate_iterations=1,
        )
        lesion_like_coverage = float(np.mean(brown_leaf_near_green))
        lesion_like_center_coverage = float(
            np.mean(brown_leaf_near_green[y0:y1, x0:x1]),
        )
        lesion_like_largest_component = self._largest_component_coverage(
            brown_leaf_near_green,
            dilate_iterations=1,
        )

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
        watermark_rows = white_text_like[int(height * 0.68) :, :]
        watermark_white_row_coverage = float(
            np.max(np.mean(watermark_rows, axis=1))
            if watermark_rows.size
            else 0.0
        )
        sky_like = (
            (brightness >= 0.62)
            & (saturation < 0.28)
            & (blue >= red * 0.95)
            & (blue >= green * 0.92)
        )
        top_sky_coverage = float(np.mean(sky_like[: int(height * 0.45), :]))
        left_dark_ratio = float(np.mean(brightness[:, :16] < 0.22))
        right_dark_ratio = float(np.mean(brightness[:, -16:] < 0.22))
        border_dark_ratio = (
            top_dark_ratio
            + bottom_dark_ratio
            + left_dark_ratio
            + right_dark_ratio
        ) / 4
        screenshot_score = (
            (0.45 * border_dark_ratio)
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
        bright_blade_shape = self._cocoa_leaf_shape_quality(bright_blade_mask)

        return {
            "score": float(score),
            "coverage": coverage,
            "centerCoverage": center_coverage,
            "greenCoverage": float(np.mean(green_leaf)),
            "warmObjectCoverage": float(np.mean(warm_object)),
            "warmObjectCenterCoverage": warm_object_center_coverage,
            "warmObjectLargestComponentCoverage": warm_object_largest_component,
            "lesionLikeCoverage": lesion_like_coverage,
            "lesionLikeCenterCoverage": lesion_like_center_coverage,
            "lesionLikeLargestComponentCoverage": lesion_like_largest_component,
            "dominantLeafRatio": component_quality["dominantLeafRatio"],
            "largeLeafComponentCount": component_quality["largeLeafComponentCount"],
            "primaryLeafRatio": shape_quality["primaryLeafRatio"],
            "primaryLeafCoverage": shape_quality["primaryLeafCoverage"],
            "primaryLeafElongation": shape_quality["primaryLeafElongation"],
            "primaryLeafFillRatio": shape_quality["primaryLeafFillRatio"],
            "primaryLeafEdgeComplexity": shape_quality[
                "primaryLeafEdgeComplexity"
            ],
            "brightBladeCoverage": bright_blade_shape["primaryLeafCoverage"],
            "brightBladeCenterCoverage": float(
                np.mean(bright_blade_mask[y0:y1, x0:x1]),
            ),
            "brightBladeElongation": bright_blade_shape[
                "primaryLeafElongation"
            ],
            "brightBladeFillRatio": bright_blade_shape["primaryLeafFillRatio"],
            "bottomDarkRatio": bottom_dark_ratio,
            "watermarkWhiteRowCoverage": watermark_white_row_coverage,
            "topSkyCoverage": top_sky_coverage,
            "screenshotScore": float(screenshot_score),
        }

    def _largest_component_coverage(
        self,
        mask: np.ndarray,
        *,
        dilate_iterations: int,
    ) -> float:
        component_mask = self._dilate_mask(mask, iterations=dilate_iterations)
        min_component_pixels = max(20, int(component_mask.size * 0.01))
        components = self._connected_components(
            component_mask,
            min_component_pixels,
        )
        largest_component = max(
            (int(component["size"]) for component in components),
            default=0,
        )
        return float(largest_component / component_mask.size)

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
            "Could not confidently match this upload to a supported "
            "cocoa leaf class. Please upload a close-up photo of a single cocoa "
            "leaf; cocoa pods, stems, wide canopy photos, and other objects are "
            "not analyzed or saved."
        )

    def _validate_class_specific_visual_evidence(
        self,
        disease_info: DiseaseInfo,
        quality: dict[str, float],
    ) -> None:
        if disease_info.diseaseId != "anthracnose":
            return

        has_lesion_like_color = (
            quality["lesionLikeCoverage"] >= 0.006
            or quality["lesionLikeCenterCoverage"] >= 0.006
            or quality["lesionLikeLargestComponentCoverage"] >= 0.006
        )
        if has_lesion_like_color:
            return

        raise NonCocoaLeafImageError(
            "The CNN predicted anthracnose, but this upload does not show "
            "enough visible cocoa-leaf disease evidence. Please upload a "
            "close-up photo of a single cocoa leaf; common compound leaves, "
            "cocoa pods, stems, and other plants are not analyzed or saved."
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

    def _save_rejected_upload(self, image_bytes: bytes, metadata: dict) -> None:
        """Save the uploaded image and a JSON sidecar with metadata for later curation."""
        try:
            uploads_dir = BACKEND_ROOT / "rejected_uploads"
            uploads_dir.mkdir(parents=True, exist_ok=True)
            ts = datetime.utcnow().strftime("%Y%m%dT%H%M%S%f")
            predicted = metadata.get("predicted_class", "unknown")
            img_name = f"rejected_{ts}_{predicted}.jpg"
            json_name = f"rejected_{ts}_{predicted}.json"
            img_path = uploads_dir / img_name
            json_path = uploads_dir / json_name
            # write image
            with open(img_path, "wb") as fh:
                fh.write(image_bytes)
            # write metadata
            with open(json_path, "w", encoding="utf-8") as fh:
                json.dump(
                    {
                        "timestamp": ts,
                        **metadata,
                    },
                    fh,
                    indent=2,
                )
        except Exception:
            logging.exception("Failed saving rejected upload")
