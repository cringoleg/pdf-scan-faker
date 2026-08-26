import tempfile
import unittest
from pathlib import Path

import pymupdf

import fake_scan


class CompletePdfTest(unittest.TestCase):
    def test_processes_every_page_and_preserves_page_sizes(self):
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "input.pdf"
            output_path = Path(directory) / "output.pdf"
            expected_sizes = [(200, 300), (400, 250)]

            with pymupdf.open() as source:
                for width, height in expected_sizes:
                    page = source.new_page(width=width, height=height)
                    page.insert_text((20, 30), "PDF scan test")
                source.save(source_path)

            result = fake_scan.main(
                [
                    str(source_path),
                    str(output_path),
                    "--dpi",
                    "72",
                    "--seed",
                    "42",
                ]
            )

            self.assertEqual(result, 0)
            with pymupdf.open(output_path) as output:
                self.assertEqual(len(output), 2)
                self.assertEqual(
                    [(round(page.rect.width), round(page.rect.height)) for page in output],
                    expected_sizes,
                )
                self.assertTrue(all(len(page.get_images()) == 1 for page in output))


if __name__ == "__main__":
    unittest.main()
