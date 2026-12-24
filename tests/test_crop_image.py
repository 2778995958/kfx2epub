import io
import sys
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kfxlib.resources import ImageResource, crop_image
from kfxlib.yj_to_image_book import KFX_IMAGE_BOOK


def png(width, height):
    """An image whose column number can be read back from each pixel."""
    image = Image.new("RGB", (width, height))
    image.putdata([(x % 256, x // 256, 0) for _ in range(height) for x in range(width)])
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def columns(data):
    with Image.open(io.BytesIO(data)) as image:
        pixels = image.convert("RGB")
        return [r + 256 * g for r, g, _ in (pixels.getpixel((x, 0)) for x in range(pixels.width))]


class StubBook:
    def __init__(self, width, height):
        self.resource = ImageResource("$284", "page.png", png(width, height), height, width)

    def get_ordered_image_resources(self):
        return ["page"], [0], []

    def get_page_count(self):
        return 0


class CropImageTest(unittest.TestCase):
    def test_no_margin_keeps_the_whole_image(self):
        with Image.open(io.BytesIO(crop_image(png(90, 70), "page", 90, 70, 0, 0, 0, 0))) as image:
            self.assertEqual(image.size, (90, 70))

    def test_margins_are_removed_exactly(self):
        with Image.open(io.BytesIO(crop_image(png(90, 70), "page", 90, 70, 10, 20, 5, 15))) as image:
            self.assertEqual(image.size, (60, 50))

    def test_split_page_halves_cover_every_column_once(self):
        for width in (300, 301):
            with self.subTest(width=width):
                book = StubBook(width, 20)
                converter = KFX_IMAGE_BOOK(book)
                converter.get_resource_image = lambda fid: book.resource
                left, right = converter.get_ordered_images(True, is_comic=True)[0]
                self.assertEqual(columns(left.raw_media) + columns(right.raw_media), list(range(width)))
                self.assertEqual(left.width + right.width, width)


if __name__ == "__main__":
    unittest.main()
