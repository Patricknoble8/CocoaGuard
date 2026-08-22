from __future__ import annotations

import io
import struct
import sys
import unittest
import zipfile
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from download_kaggle_cassava_negatives import parse_central_directory, parse_zip_entries


class KaggleCassavaDownloadTest(unittest.TestCase):
    def test_parses_a_standard_zip_central_directory(self) -> None:
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as payload:
            payload.writestr("healthy/leaf.jpg", b"leaf-bytes")

        data = archive.getvalue()
        central_offset, central_size = parse_central_directory(data)
        entries = parse_zip_entries(data[central_offset : central_offset + central_size])

        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].name, "healthy/leaf.jpg")
        self.assertEqual(entries[0].compression, zipfile.ZIP_DEFLATED)


if __name__ == "__main__":
    unittest.main()
