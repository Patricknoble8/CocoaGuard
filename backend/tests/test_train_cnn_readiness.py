from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.disease_catalog import TRAINING_CLASS_ORDER
from train_cnn import (
    cassava_rejection_paths,
    compute_class_weights,
    dataset_readiness_warnings,
    enforce_dataset_readiness,
)


def records_for_counts(*counts: int) -> list[tuple[Path, int]]:
    records: list[tuple[Path, int]] = []
    for class_index, count in enumerate(counts):
        for item_index in range(count):
            records.append((Path(f"class-{class_index}-{item_index}.jpg"), class_index))
    return records


class TrainCnnReadinessTest(unittest.TestCase):
    def test_class_weights_are_capped_for_tiny_rejection_class(self) -> None:
        train_records = records_for_counts(100, 100, 100, 2)

        weights = compute_class_weights(
            train_records,
            TRAINING_CLASS_ORDER,
            max_class_weight=10.0,
        )

        self.assertEqual(weights[3], 10.0)
        self.assertLess(weights[0], weights[3])

    def test_readiness_warns_for_small_rejection_class(self) -> None:
        warnings = dataset_readiness_warnings(
            train_records=records_for_counts(100, 100, 100, 2),
            validation_records=records_for_counts(20, 20, 20, 1),
            test_records=records_for_counts(20, 20, 20, 1),
            class_order=TRAINING_CLASS_ORDER,
            min_class_images=25,
            min_rejection_images=100,
        )

        self.assertTrue(
            any("not_cocoa_leaf has 4 images" in warning for warning in warnings),
        )
        self.assertTrue(
            any("Dataset is heavily imbalanced" in warning for warning in warnings),
        )

    def test_readiness_requires_cassava_examples_for_rejection_class(self) -> None:
        warnings = dataset_readiness_warnings(
            train_records=records_for_counts(100, 100, 100, 20),
            validation_records=records_for_counts(20, 20, 20, 5),
            test_records=records_for_counts(20, 20, 20, 5),
            class_order=TRAINING_CLASS_ORDER,
            min_class_images=25,
            min_rejection_images=25,
            min_cassava_rejection_images=10,
        )

        self.assertTrue(
            any("not_cocoa_leaf has 0 cassava image(s)" in warning for warning in warnings),
        )

    def test_cassava_rejection_paths_reads_importer_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            rejection_root = Path(temp_dir) / "not_cocoa_leaf"
            rejection_root.mkdir()
            image_path = rejection_root / "non_cocoa_example.jpg"
            image_path.write_bytes(b"image")
            (rejection_root / "provenance.json").write_text(
                json.dumps(
                    {"version": 1, "images": {"non_cocoa_example.jpg": {"tags": ["cassava"]}}},
                ),
                encoding="utf-8",
            )

            found = cassava_rejection_paths([(image_path, 3)])

        self.assertEqual(found, {image_path})

    def test_readiness_gate_blocks_training_by_default(self) -> None:
        warnings = ["not_cocoa_leaf has 14 images; collect at least 500"]

        with self.assertRaises(SystemExit):
            enforce_dataset_readiness(
                warnings,
                allow_unready_training=False,
            )

        enforce_dataset_readiness(
            warnings,
            allow_unready_training=True,
        )


if __name__ == "__main__":
    unittest.main()
