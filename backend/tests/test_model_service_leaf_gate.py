from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageDraw

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.disease_catalog import get_disease_info
from app.model_service import CnnModelService, NonCocoaLeafImageError


def make_service(**overrides: object) -> CnnModelService:
    settings_values = {
        "model_path": BACKEND_ROOT / "models" / "cnn-cocoa-leaf-v1.keras",
        "min_cocoa_leaf_score": 0.42,
        "min_cocoa_leaf_coverage": 0.35,
        "min_cocoa_leaf_center_coverage": 0.35,
        "min_cocoa_green_leaf_coverage": 0.20,
        "min_dominant_leaf_ratio": 0.45,
        "max_leaf_component_count": 3,
        "min_primary_leaf_ratio": 0.62,
        "min_primary_leaf_coverage": 0.30,
        "min_cocoa_leaf_elongation": 1.35,
        "max_cocoa_leaf_elongation": 5.75,
        "min_primary_leaf_fill_ratio": 0.38,
        "max_primary_leaf_edge_complexity": 7.25,
        "min_prediction_confidence": 0.45,
        "min_healthy_prediction_confidence": 0.50,
    }
    settings_values.update(overrides)
    settings = SimpleNamespace(**settings_values)
    return CnnModelService(settings)  # type: ignore[arg-type]


def single_leaf_image() -> Image.Image:
    image = Image.new("RGB", (640, 640), (102, 86, 58))
    draw = ImageDraw.Draw(image)
    draw.ellipse((170, 45, 470, 600), fill=(64, 143, 62), outline=(38, 96, 43), width=8)
    draw.line((320, 75, 320, 570), fill=(155, 201, 120), width=8)
    return image


def many_leaf_cluster_image() -> Image.Image:
    image = Image.new("RGB", (640, 640), (102, 86, 58))
    draw = ImageDraw.Draw(image)
    positions = (
        (45, 55),
        (235, 45),
        (425, 65),
        (70, 245),
        (260, 250),
        (445, 245),
        (55, 445),
        (250, 440),
        (430, 430),
    )
    for x, y in positions:
        draw.ellipse((x, y, x + 120, y + 95), fill=(62, 142, 65), outline=(38, 96, 43), width=5)
        draw.line((x + 60, y + 10, x + 60, y + 85), fill=(142, 196, 112), width=4)
    return image


def connected_leaf_cluster_image() -> Image.Image:
    image = Image.new("RGB", (640, 640), (102, 86, 58))
    draw = ImageDraw.Draw(image)
    positions = (
        (90, 120, 260, 310),
        (210, 80, 390, 290),
        (360, 130, 540, 330),
        (120, 320, 310, 510),
        (300, 300, 500, 540),
    )
    for box in positions:
        draw.ellipse(box, fill=(62, 142, 65), outline=(38, 96, 43), width=5)
    draw.rectangle((235, 230, 420, 390), fill=(62, 142, 65))
    return image


def broad_lobed_leaf_image() -> Image.Image:
    image = Image.new("RGB", (640, 640), (102, 86, 58))
    draw = ImageDraw.Draw(image)
    lobes = (
        (210, 55, 430, 285),
        (70, 190, 300, 440),
        (320, 190, 550, 440),
        (190, 330, 450, 610),
        (190, 180, 450, 470),
    )
    for box in lobes:
        draw.ellipse(box, fill=(64, 143, 62), outline=(38, 96, 43), width=6)
    draw.line((320, 95, 320, 585), fill=(155, 201, 120), width=8)
    return image


class LeafGateTest(unittest.TestCase):
    def test_single_dominant_leaf_passes_quality_gate(self) -> None:
        service = make_service()

        service._validate_cocoa_leaf_scan(single_leaf_image())

    def test_real_training_dataset_leaf_passes_quality_gate(self) -> None:
        service = make_service()
        dataset_image = (
            BACKEND_ROOT
            / "data"
            / "cocoa-leaf"
            / "healthy"
            / "-5805312977254070876_121-14_5_39_000.jpg"
        )

        with Image.open(dataset_image) as image:
            service._validate_cocoa_leaf_scan(image.convert("RGB"))

    def test_real_training_dataset_predictions_clear_confidence_gate(self) -> None:
        service = make_service()

        service._validate_prediction_confidence(get_disease_info("healthy"), 0.5753)
        service._validate_prediction_confidence(
            get_disease_info("anthracnose"),
            0.4748,
        )
        service._validate_prediction_confidence(get_disease_info("cssvd"), 0.6252)

        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_prediction_confidence(
                get_disease_info("healthy"),
                0.40,
            )

    def test_real_cssvd_training_image_is_accepted_and_classified(self) -> None:
        service = make_service()
        image_path = (
            BACKEND_ROOT
            / "data"
            / "cocoa-leaf"
            / "cssvd"
            / "-5805312977254070859_121-14_2_22_000.jpg"
        )

        result = service.predict(image_path.read_bytes())

        self.assertEqual(result.disease_info.diseaseId, "cssvd")
        self.assertGreater(result.confidence, 60.0)

    def test_screenshot_like_image_is_rejected(self) -> None:
        service = make_service()
        image = Image.new("RGB", (720, 1280), (248, 248, 248))
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, 719, 72), fill=(18, 18, 18))
        draw.rectangle((0, 1208, 719, 1279), fill=(18, 18, 18))
        draw.text((68, 220), "CocoaGuard", fill=(28, 28, 28))
        draw.text((68, 290), "Upload a leaf image", fill=(28, 28, 28))

        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_cocoa_leaf_scan(image)

    def test_landscape_browser_screenshot_is_rejected(self) -> None:
        service = make_service()
        image = Image.new("RGB", (1365, 768), (243, 240, 222))
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, 1364, 92), fill=(74, 47, 16))
        draw.rectangle((0, 92, 270, 767), fill=(230, 236, 211))
        draw.rectangle((320, 180, 675, 620), fill=(240, 237, 226))
        draw.rectangle((710, 180, 1300, 620), fill=(241, 239, 231))
        draw.rectangle((0, 725, 1364, 767), fill=(34, 34, 34))
        draw.text((360, 240), "Upload leaf image", fill=(58, 58, 58))
        draw.text((360, 300), "Healthy Leaf", fill=(34, 84, 41))
        draw.text((360, 360), "Analysis complete", fill=(34, 84, 41))

        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_cocoa_leaf_scan(image)


if __name__ == "__main__":
    unittest.main()
