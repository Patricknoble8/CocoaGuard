from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _env_path(name: str, default: str) -> Path:
    value = os.environ.get(name, default).strip()
    path = Path(value)
    return path if path.is_absolute() else BACKEND_ROOT / path


def _env_optional_path(name: str, default: str | None = None) -> Path | None:
    value = os.environ.get(name, default or "")
    if value is None or value.strip() == "":
        return None
    path = Path(value.strip())
    return path if path.is_absolute() else BACKEND_ROOT / path


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off"}


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return float(raw)


def _env_list(name: str, default: tuple[str, ...]) -> list[str]:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return list(default)
    return [item.strip() for item in raw.split(",") if item.strip()]


def _default_firebase_credentials() -> str | None:
    expected = BACKEND_ROOT / "secrets" / "firebase-service-account.json"
    if expected.exists():
        return str(expected)

    secrets_dir = BACKEND_ROOT / "secrets"
    if not secrets_dir.exists():
        return None

    candidates = sorted(secrets_dir.glob("*.json"))
    return str(candidates[0]) if candidates else None


@dataclass(frozen=True)
class Settings:
    app_name: str = "CocoaGuard CNN Inference API"
    model_id: str = os.environ.get("COCOA_MODEL_ID", "cnn-cocoa-leaf-v1")
    model_label: str = os.environ.get("COCOA_MODEL_LABEL", "Cocoa Leaf CNN")
    model_architecture: str = "cnn"
    model_architecture_name: str = "Convolutional Neural Network"
    model_version: str = os.environ.get("COCOA_MODEL_VERSION", "1.0")
    model_path: Path = _env_path(
        "COCOA_MODEL_PATH",
        "models/cnn-cocoa-leaf-v1.keras",
    )
    image_size: int = _env_int("COCOA_IMAGE_SIZE", 224)
    max_upload_mb: int = _env_int("COCOA_MAX_UPLOAD_MB", 10)
    min_cocoa_leaf_score: float = _env_float("COCOA_MIN_LEAF_SCORE", 0.42)
    min_cocoa_leaf_coverage: float = _env_float("COCOA_MIN_LEAF_COVERAGE", 0.35)
    min_cocoa_leaf_center_coverage: float = _env_float(
        "COCOA_MIN_LEAF_CENTER_COVERAGE",
        0.35,
    )
    min_cocoa_green_leaf_coverage: float = _env_float(
        "COCOA_MIN_GREEN_LEAF_COVERAGE",
        0.20,
    )
    min_dominant_leaf_ratio: float = _env_float(
        "COCOA_MIN_DOMINANT_LEAF_RATIO",
        0.45,
    )
    max_leaf_component_count: int = _env_int("COCOA_MAX_LEAF_COMPONENTS", 3)
    min_primary_leaf_ratio: float = _env_float(
        "COCOA_MIN_PRIMARY_LEAF_RATIO",
        0.62,
    )
    min_primary_leaf_coverage: float = _env_float(
        "COCOA_MIN_PRIMARY_LEAF_COVERAGE",
        0.30,
    )
    min_cocoa_leaf_elongation: float = _env_float(
        "COCOA_MIN_LEAF_ELONGATION",
        1.35,
    )
    max_cocoa_leaf_elongation: float = _env_float(
        "COCOA_MAX_LEAF_ELONGATION",
        5.75,
    )
    min_primary_leaf_fill_ratio: float = _env_float(
        "COCOA_MIN_PRIMARY_LEAF_FILL_RATIO",
        0.38,
    )
    max_primary_leaf_edge_complexity: float = _env_float(
        "COCOA_MAX_PRIMARY_LEAF_EDGE_COMPLEXITY",
        7.25,
    )
    min_prediction_confidence: float = _env_float(
        "COCOA_MIN_PREDICTION_CONFIDENCE",
        0.60,
    )
    min_healthy_prediction_confidence: float = _env_float(
        "COCOA_MIN_HEALTHY_CONFIDENCE",
        0.70,
    )
    debug_prediction_verbose: bool = _env_bool("COCOA_DEBUG_PREDICTION_VERBOSE", False)
    species_gate_enabled: bool = _env_bool("COCOA_SPECIES_GATE_ENABLED", True)
    species_gate_model_path: Path = _env_path(
        "COCOA_SPECIES_GATE_MODEL_PATH",
        "models/cocoa-species-gate-v4.keras",
    )
    species_gate_head_path: Path = _env_path(
        "COCOA_SPECIES_GATE_HEAD_PATH",
        "models/cocoa-species-gate.npz",
    )
    species_gate_feature_layer: str = os.environ.get(
        "COCOA_SPECIES_GATE_FEATURE_LAYER",
        "dense",
    )
    min_not_cocoa_species_confidence: float = _env_float(
        "COCOA_MIN_NOT_COCOA_SPECIES_CONFIDENCE",
        0.75,
    )
    cassava_gate_enabled: bool = _env_bool("COCOA_CASSAVA_GATE_ENABLED", True)
    cassava_gate_model_url: str = os.environ.get(
        "COCOA_CASSAVA_GATE_MODEL_URL",
        "https://tfhub.dev/google/cropnet/classifier/cassava_disease_V1/2",
    )
    min_cassava_gate_confidence: float = _env_float(
        "COCOA_MIN_CASSAVA_GATE_CONFIDENCE",
        0.70,
    )
    cors_origins: list[str] = None  # type: ignore[assignment]
    cors_origin_regex: str | None = os.environ.get(
        "COCOA_CORS_ORIGIN_REGEX",
        r"^http://(localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3})(:300[0-9])?$",
    )
    firebase_enabled: bool = _env_bool("FIREBASE_ENABLED", True)
    firebase_project_id: str | None = os.environ.get("FIREBASE_PROJECT_ID")
    firebase_credentials_path: Path | None = _env_optional_path(
        "FIREBASE_SERVICE_ACCOUNT",
        _default_firebase_credentials(),
    )

    def __post_init__(self) -> None:
        if self.cors_origins is None:
            object.__setattr__(
                self,
                "cors_origins",
                _env_list(
                    "COCOA_CORS_ORIGINS",
                    (
                        "http://localhost:3000",
                        "http://localhost:3001",
                        "http://127.0.0.1:3000",
                        "http://127.0.0.1:3001",
                        "http://192.168.149.20:3000",
                    ),
                ),
            )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
