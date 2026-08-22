from __future__ import annotations

import sys
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.disease_catalog import get_disease_info
from app.model_service import CnnModelService, NonCocoaLeafImageError


def make_service(**overrides: object) -> CnnModelService:
    settings_values = {
        "model_path": BACKEND_ROOT / "models" / "cnn-cocoa-leaf-v1.keras",
        "image_size": 224,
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
        "min_prediction_confidence": 0.60,
        "min_healthy_prediction_confidence": 0.70,
        "species_gate_enabled": False,
        "species_gate_model_path": None,
        "species_gate_head_path": None,
        "species_gate_feature_layer": "dense",
        "min_not_cocoa_species_confidence": 0.75,
        "cassava_gate_enabled": False,
        "min_cassava_gate_confidence": 0.80,
    }
    settings_values.update(overrides)
    settings = SimpleNamespace(**settings_values)
    return CnnModelService(settings)  # type: ignore[arg-type]


class FakeAnthracnoseModel:
    input_shape = (None, 224, 224, 3)

    def predict(self, tensor: object, verbose: int = 0) -> list[list[float]]:
        return [[0.02, 0.96, 0.02]]


class FakeCssvdModel:
    input_shape = (None, 224, 224, 3)

    def __init__(self) -> None:
        self.predicted = False

    def predict(self, tensor: object, verbose: int = 0) -> list[list[float]]:
        self.predicted = True
        return [[0.98, 0.01, 0.01]]


class FakeCassavaGate:
    def __call__(self, tensor: object) -> list[list[float]]:
        return [[0.01, 0.01, 0.01, 0.01, 0.94, 0.02]]


class FakeDiseasedCassavaGate:
    def __call__(self, tensor: object) -> list[list[float]]:
        return [[0.94, 0.01, 0.01, 0.01, 0.01, 0.02]]


class FakeNonCocoaSpeciesClassifier:
    def __init__(self) -> None:
        self.training_modes: list[bool | None] = []

    def __call__(self, tensor: object, training: bool | None = None) -> list[list[float]]:
        self.training_modes.append(training)
        return [[0.01, 0.99]]


def image_bytes(image: Image.Image) -> bytes:
    output = BytesIO()
    image.save(output, format="JPEG")
    return output.getvalue()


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


def cocoa_pod_image() -> Image.Image:
    image = Image.new("RGB", (640, 640), (80, 110, 52))
    draw = ImageDraw.Draw(image)
    draw.ellipse((205, 80, 435, 560), fill=(188, 116, 35), outline=(91, 62, 24), width=8)
    for x in range(230, 430, 32):
        draw.line((x, 105, x - 25, 545), fill=(122, 72, 20), width=5)
    draw.ellipse((60, 60, 210, 200), fill=(63, 139, 65))
    draw.ellipse((455, 370, 610, 520), fill=(58, 132, 60))
    return image


def broad_common_leaf_image() -> Image.Image:
    image = Image.new("RGB", (640, 640), (102, 86, 58))
    draw = ImageDraw.Draw(image)
    draw.ellipse((80, 150, 560, 500), fill=(64, 143, 62), outline=(38, 96, 43), width=8)
    draw.line((100, 325, 540, 325), fill=(155, 201, 120), width=8)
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


def green_palmate_leaf_image() -> Image.Image:
    image = Image.new("RGB", (640, 640), (48, 82, 45))
    draw = ImageDraw.Draw(image)
    center = (320, 285)
    leaflets = (
        (278, 42, 362, 300),
        (160, 112, 310, 348),
        (330, 110, 485, 348),
        (88, 250, 292, 440),
        (348, 250, 555, 440),
        (180, 350, 340, 590),
        (300, 350, 460, 590),
    )
    stems = ((320, 610), (172, 70), (468, 76), (84, 474), (554, 472))
    for end in stems:
        draw.line((center[0], center[1], end[0], end[1]), fill=(150, 49, 68), width=8)
    for box in leaflets:
        draw.ellipse(box, fill=(56, 134, 71), outline=(30, 88, 48), width=5)
    return image


def maize_blade_image() -> Image.Image:
    image = Image.new("RGB", (640, 640), (14, 43, 18))
    draw = ImageDraw.Draw(image)
    blade = ((102, -20), (260, -20), (565, 660), (395, 660))
    draw.polygon(blade, fill=(101, 187, 55), outline=(62, 126, 38))
    for offset in range(-30, 170, 20):
        draw.line(
            ((175 + offset, 0), (475 + offset, 640)),
            fill=(173, 222, 93),
            width=3,
        )
    return image


def watermarked_stock_leaf_image() -> Image.Image:
    image = single_leaf_image()
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 545, 639, 639), fill=(246, 246, 246))
    draw.rectangle((470, 545, 639, 639), fill=(8, 8, 8))
    draw.text((40, 575), "stock-photo.example", fill=(86, 86, 86))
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

    def test_challenging_anthracnose_leaves_pass_quality_gate(self) -> None:
        service = make_service()
        dataset_images = (
            "1635894688116_000.jpg",
            "1635609328245_001.jpg",
            "1635717679744_000.jpg",
            "1635894654091_002.jpg",
        )

        for image_name in dataset_images:
            with self.subTest(image_name=image_name):
                dataset_image = (
                    BACKEND_ROOT / "data" / "cocoa-leaf" / "anthracnose" / image_name
                )

                with Image.open(dataset_image) as image:
                    service._validate_cocoa_leaf_scan(image.convert("RGB"))

    def test_empty_non_screenshot_background_is_rejected(self) -> None:
        service = make_service()
        image = Image.new("RGB", (640, 640), (85, 65, 44))
        draw = ImageDraw.Draw(image)
        for y in range(0, 640, 40):
            draw.line((0, y, 640, y + 80), fill=(105, 78, 50), width=18)

        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_cocoa_leaf_scan(image)

    def test_cocoa_pod_like_upload_is_rejected(self) -> None:
        service = make_service()

        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_cocoa_leaf_scan(cocoa_pod_image())

    def test_many_leaf_cluster_is_rejected(self) -> None:
        service = make_service()

        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_cocoa_leaf_scan(many_leaf_cluster_image())

    def test_broad_single_leaf_is_left_for_the_species_gate(self) -> None:
        service = make_service()

        service._validate_cocoa_leaf_scan(broad_common_leaf_image())

    def test_lobed_single_leaf_is_left_for_the_species_gate(self) -> None:
        service = make_service()

        service._validate_cocoa_leaf_scan(broad_lobed_leaf_image())

    def test_long_monocot_blade_is_rejected(self) -> None:
        service = make_service()

        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_cocoa_leaf_scan(maize_blade_image())

    def test_field_maize_cluster_is_rejected(self) -> None:
        service = make_service()
        image_path = (
            BACKEND_ROOT
            / "data"
            / "invalid-uploads"
            / "public-commons"
            / "maize-leaves"
            / "corn-leaf-d14cddb4a6bc.jpg"
        )
        with Image.open(image_path) as image:
            with self.assertRaises(NonCocoaLeafImageError):
                service._validate_cocoa_leaf_scan(image.convert("RGB"))

    def test_wide_maize_field_is_rejected(self) -> None:
        service = make_service()
        image_path = (
            BACKEND_ROOT
            / "data"
            / "invalid-uploads"
            / "public-commons"
            / "maize-fields"
            / "maize-field-leaves-f15b1d8cca3b.jpg"
        )
        with Image.open(image_path) as image:
            with self.assertRaises(NonCocoaLeafImageError):
                service._validate_cocoa_leaf_scan(image.convert("RGB"))

    def test_watermarked_stock_leaf_image_is_rejected(self) -> None:
        service = make_service()

        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_cocoa_leaf_scan(watermarked_stock_leaf_image())

    def test_green_palmate_leaf_is_not_accepted_as_anthracnose(self) -> None:
        service = make_service()
        quality = service._leaf_scan_quality(green_palmate_leaf_image())

        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_class_specific_visual_evidence(
                get_disease_info("anthracnose"),
                quality,
            )

    def test_cassava_like_leaf_is_rejected_even_with_high_anthracnose_score(self) -> None:
        service = make_service()
        service._model = FakeAnthracnoseModel()
        service._class_order = ("cssvd", "anthracnose", "healthy")

        with self.assertRaises(NonCocoaLeafImageError):
            service.predict(image_bytes(green_palmate_leaf_image()))

    def test_cassava_species_gate_runs_before_cocoa_disease_model(self) -> None:
        service = make_service(cassava_gate_enabled=True)
        cocoa_model = FakeCssvdModel()
        service._model = cocoa_model
        service._class_order = ("cssvd", "anthracnose", "healthy")
        service._cassava_gate = FakeCassavaGate()

        with self.assertRaisesRegex(NonCocoaLeafImageError, "cassava leaf"):
            service.predict(image_bytes(green_palmate_leaf_image()))

        self.assertFalse(cocoa_model.predicted)

    def test_diseased_cassava_gate_output_is_rejected(self) -> None:
        service = make_service(cassava_gate_enabled=True)
        service._cassava_gate = FakeDiseasedCassavaGate()

        with self.assertRaisesRegex(NonCocoaLeafImageError, "cassava leaf"):
            service._validate_not_cassava(green_palmate_leaf_image())

    def test_species_gate_rejects_non_cocoa_leaf_before_disease_cnn(self) -> None:
        service = make_service(species_gate_enabled=True)
        classifier = FakeNonCocoaSpeciesClassifier()
        service._species_classifier = classifier

        with self.assertRaisesRegex(NonCocoaLeafImageError, "does not appear"):
            service._validate_cocoa_species(single_leaf_image(), object())

        self.assertEqual(classifier.training_modes, [False])

    def test_low_confidence_disease_predictions_are_rejected(self) -> None:
        service = make_service()

        service._validate_prediction_confidence(get_disease_info("healthy"), 0.7419)
        service._validate_prediction_confidence(get_disease_info("cssvd"), 0.6252)

        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_prediction_confidence(
                get_disease_info("healthy"),
                0.59,
            )

        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_prediction_confidence(
                get_disease_info("anthracnose"),
                0.4748,
            )

        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_prediction_confidence(
                get_disease_info("cssvd"),
                0.47,
            )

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
