"""Selection of pages from embedded PDF resources, using a synthetic PDF only.

Run from the repository root:
    python -m unittest discover -s tests -v
"""
import io
import sys
import unittest
from pathlib import Path

import pypdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kfxlib.resources import PdfImageResource  # noqa: E402

TOTAL_PAGES = 5


def make_pdf():
    """Build a PDF in which the width of each page is 100 times its page number."""
    writer = pypdf.PdfWriter()
    for page_num in range(1, TOTAL_PAGES + 1):
        writer.add_blank_page(width=page_num * 100, height=100)

    outfile = io.BytesIO()
    writer.write(outfile)
    return outfile.getvalue()


class PageNumberRangesTest(unittest.TestCase):
    def select_pages(self, page_nums):
        """Append the ranges the way combine_images_into_pdf() does and return the page numbers obtained."""
        resource = PdfImageResource("test.pdf", make_pdf(), page_nums[0] - 1, TOTAL_PAGES)
        resource.page_nums = list(page_nums)

        writer = pypdf.PdfWriter()
        for page_range in resource.page_number_ranges():
            writer.append(fileobj=io.BytesIO(resource.raw_media), pages=page_range)

        return [int(page.mediabox.width) // 100 for page in writer.pages]

    def test_selects_the_requested_pages(self):
        for page_nums in ([1], [3], [TOTAL_PAGES], [2, 3, 4], [1, 2, 4, 5], [4, 2], [2, 2]):
            with self.subTest(page_nums=page_nums):
                self.assertEqual(self.select_pages(page_nums), page_nums)


if __name__ == "__main__":
    unittest.main()
