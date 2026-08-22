from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from download_plantvillage_negatives import class_directory_url, existing_entries
from import_invalid_uploads import image_paths, source_tags


class NegativeDataScriptsTest(unittest.TestCase):
    def test_plantvillage_directory_url_escapes_directory_name(self) -> None:
        url = class_directory_url("Corn_(maize)___healthy")

        self.assertIn("Corn_%28maize%29___healthy", url)
        self.assertIn("ref=7f7ecc7e1eaca78107e3affe7cb5abd9427e139a", url)

    def test_existing_entries_skips_invalid_manifest_records(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            manifest_path = Path(temp_dir) / "manifest.json"
            manifest_path.write_text(
                json.dumps(
                    [
                        {
                            "file": "maize/example.jpg",
                            "plant_class": "Corn_(maize)___healthy",
                            "source": "PlantVillage Dataset",
                            "source_url": "https://example.test/source.jpg",
                            "repository": "example/repo",
                            "revision": "abc123",
                            "width": 640,
                            "height": 480,
                            "sha256": "abc",
                        },
                        {"file": "broken.jpg"},
                    ],
                ),
                encoding="utf-8",
            )

            entries, urls, hashes = existing_entries(manifest_path)

        self.assertEqual(len(entries), 1)
        self.assertEqual(urls, {"https://example.test/source.jpg"})
        self.assertEqual(hashes, {"abc"})

    def test_image_paths_uses_supported_extensions(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source_dir = Path(temp_dir)
            (source_dir / "leaf.jpg").write_bytes(b"jpeg")
            (source_dir / "manifest.json").write_text("{}", encoding="utf-8")

            paths = image_paths(source_dir)

        self.assertEqual([path.name for path in paths], ["leaf.jpg"])

    def test_source_tags_marks_cassava_and_manioc_sources(self) -> None:
        self.assertEqual(source_tags(Path("downloads/cassava/leaf.jpg")), {"cassava"})
        self.assertEqual(source_tags(Path("downloads/manioc/leaf.jpg")), {"cassava"})
        self.assertEqual(source_tags(Path("downloads/maize/leaf.jpg")), set())
