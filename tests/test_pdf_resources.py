"""Standalone (non-calibre) PDF handling, using synthetic PDFs only.

Run from the repository root:
    python -m unittest discover -s tests -v
"""
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image
import pypdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kfxlib import resources  # noqa: E402
from kfxlib.yj_to_image_book import combine_images_into_pdf  # noqa: E402

RED = (255, 0, 0)
BLUE = (0, 0, 255)


def make_image(color, size=(72, 144), fmt="PNG"):
    outfile = io.BytesIO()
    Image.new("RGB", size, color).save(outfile, fmt)
    return outfile.getvalue()


def make_pdf(*pages):
    """Build a PDF with one solid color page for each (color, size in points)."""
    images = [Image.new("RGB", size, color) for color, size in pages]
    outfile = io.BytesIO()
    images[0].save(outfile, "PDF", save_all=True, append_images=images[1:], resolution=72)
    return outfile.getvalue()


class ConvertPdfPageToJpegTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(resources, "calibre_numeric_version", None)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.pdf_data = make_pdf((RED, (72, 144)), (BLUE, (144, 72)))

    def assert_page(self, page_num, color, size):
        jpeg_data = resources.convert_pdf_page_to_jpeg("test.pdf", self.pdf_data, page_num)
        self.assertEqual(jpeg_data[:2], b"\xff\xd8")
        self.assertEqual(jpeg_data[-2:], b"\xff\xd9")

        with Image.open(io.BytesIO(jpeg_data)) as img:
            self.assertEqual(img.format, "JPEG")
            scale = resources.PDF_TO_IMAGE_DPI / 72
            self.assertEqual(img.size, (round(size[0] * scale), round(size[1] * scale)))
            pixel = img.convert("RGB").getpixel((img.width // 2, img.height // 2))

        for actual, expected in zip(pixel, color):
            self.assertAlmostEqual(actual, expected, delta=10)

    def test_renders_the_requested_page(self):
        self.assert_page(1, RED, (72, 144))
        self.assert_page(2, BLUE, (144, 72))

    def test_page_out_of_range(self):
        for page_num in (0, 3):
            with self.subTest(page_num=page_num), self.assertRaisesRegex(ValueError, "out of range"):
                resources.convert_pdf_page_to_jpeg("test.pdf", self.pdf_data, page_num)

    def test_missing_pypdfium2(self):
        with mock.patch.dict(sys.modules, {"pypdfium2": None}):
            with self.assertRaisesRegex(RuntimeError, "pypdfium2 is required"):
                resources.convert_pdf_page_to_jpeg("test.pdf", self.pdf_data, 1)


class CombineImagesIntoPdfTest(unittest.TestCase):
    def test_combines_pdfs_and_images(self):
        ordered_images = [
            resources.PdfImageResource("one.pdf", make_pdf((RED, (72, 144))), 0, None),
            resources.PdfImageResource("two.pdf", make_pdf((BLUE, (144, 72))), 0, None),
            resources.ImageResource("$284", "three.png", make_image(RED), 144, 72),
            resources.ImageResource("$285", "four.jpg", make_image(BLUE, fmt="JPEG"), 144, 72),
            ]
        pdf_data = combine_images_into_pdf(ordered_images, {"/Title": "Synthetic", "/Author": "Nobody"})

        self.assertIsNotNone(pdf_data)
        reader = pypdf.PdfReader(io.BytesIO(pdf_data))
        self.assertEqual(len(reader.pages), 4)
        self.assertEqual(reader.metadata.title, "Synthetic")
        self.assertEqual(reader.metadata.author, "Nobody")
        self.assertEqual([float(v) for v in reader.pages[0].mediabox[2:]], [72, 144])
        self.assertEqual([float(v) for v in reader.pages[1].mediabox[2:]], [144, 72])

    def test_adds_metadata_to_a_single_pdf(self):
        ordered_images = [resources.PdfImageResource("one.pdf", make_pdf((RED, (72, 144))), 0, None)]
        pdf_data = combine_images_into_pdf(ordered_images, {"/Title": "Synthetic"})

        self.assertIsNotNone(pdf_data)
        reader = pypdf.PdfReader(io.BytesIO(pdf_data))
        self.assertEqual(len(reader.pages), 1)
        self.assertEqual(reader.metadata.title, "Synthetic")


if __name__ == "__main__":
    unittest.main()
