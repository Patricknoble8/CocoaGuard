from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageDraw

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.model_service import CnnModelService, NonCocoaLeafImageError


def make_service(**overrides: object) -> CnnModelService:
    settings_values = {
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

    def test_multiple_separate_leaves_are_rejected(self) -> None:
        service = make_service(
            min_cocoa_leaf_score=0.0,
            min_cocoa_leaf_coverage=0.0,
            min_cocoa_leaf_center_coverage=0.0,
            min_cocoa_green_leaf_coverage=0.0,
        )

        quality = service._leaf_scan_quality(many_leaf_cluster_image())

        self.assertGreater(quality["largeLeafComponentCount"], 3)
        self.assertLess(quality["dominantLeafRatio"], 0.45)
        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_cocoa_leaf_scan(many_leaf_cluster_image())

    def test_connected_leaf_cluster_is_rejected(self) -> None:
        service = make_service(
            min_cocoa_leaf_score=0.0,
            min_cocoa_leaf_coverage=0.0,
            min_cocoa_leaf_center_coverage=0.0,
            min_cocoa_green_leaf_coverage=0.0,
            min_dominant_leaf_ratio=0.0,
            max_leaf_component_count=99,
        )

        quality = service._leaf_scan_quality(connected_leaf_cluster_image())

        self.assertLess(quality["primaryLeafElongation"], 1.35)
        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_cocoa_leaf_scan(connected_leaf_cluster_image())

    def test_broad_lobed_non_cocoa_leaf_is_rejected(self) -> None:
        service = make_service(
            min_cocoa_leaf_score=0.0,
            min_cocoa_leaf_coverage=0.0,
            min_cocoa_leaf_center_coverage=0.0,
            min_cocoa_green_leaf_coverage=0.0,
            min_dominant_leaf_ratio=0.0,
            max_leaf_component_count=99,
            min_primary_leaf_ratio=0.0,
            min_primary_leaf_coverage=0.0,
            min_primary_leaf_fill_ratio=0.0,
        )

        quality = service._leaf_scan_quality(broad_lobed_leaf_image())

        self.assertLess(quality["primaryLeafElongation"], 1.35)
        with self.assertRaises(NonCocoaLeafImageError):
            service._validate_cocoa_leaf_scan(broad_lobed_leaf_image())


if __name__ == "__main__":
    unittest.main()
