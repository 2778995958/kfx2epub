import datetime
import io
import sys
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kfxlib.epub_output import EPUB_Output, OutputFile  # noqa: E402
from kfxlib.yj_to_epub_resources import KFX_EPUB_Resources  # noqa: E402


class StubResources(KFX_EPUB_Resources):
    IMAGE_FILEPATH = EPUB_Output.IMAGE_FILEPATH

    def unique_part_of_local_symbol(self, r):
        return r

    def prefix_unique_part_of_symbol(self, u, t):
        return u


def location_filename(location):
    stub = StubResources()
    stub.oebps_files = {}
    return stub.resource_location_filename(location, "", stub.IMAGE_FILEPATH)


class ResourceLocationFilenameTest(unittest.TestCase):

    def test_dot_segments_are_neutralised(self):
        for location in [
                "../../../evil.jpg", "a/../../../b.png", "./x.jpg", "..", ".", "../..", "a/..",
                "/../x.jpg", "resource/../../e.jpg"]:
            with self.subTest(location=location):
                filename = location_filename(location)
                self.assertTrue(filename.startswith("/image/"), filename)
                segments = filename.split("/")
                self.assertNotIn(".", segments)
                self.assertNotIn("..", segments)

    def test_ordinary_names_are_unchanged(self):
        for location, expected in [
                ("resource/rsrc1A.jpg", "/image/rsrc1A.jpg"),
                ("image/abc.png", "/image/abc.png"),
                ("fonts/x.ttf", "/image/fonts/x.ttf"),
                ("/abs.jpg", "/image/_abs.jpg"),
                ("C:/x.jpg", "/image/C_/x.jpg"),
                ("a//b.jpg", "/image/a/x/b.jpg"),
                ("a/.hidden/b.png", "/image/a/.hidden/b.png"),
                ("a..b/c...d.jpg", "/image/a..b/c...d.jpg"),
                ("resource/.../x.jpg", "/image/.../x.jpg")]:
            with self.subTest(location=location):
                self.assertEqual(location_filename(location), expected)


def zip_names(filenames):
    book = EPUB_Output.__new__(EPUB_Output)
    book.source_modified_time = datetime.datetime(2020, 1, 1)
    book.oebps_files = {name: OutputFile(b"data", "application/octet-stream") for name in filenames}

    with zipfile.ZipFile(io.BytesIO(book.zip_epub())) as zf:
        return zf.namelist()


class ZipEpubGuardTest(unittest.TestCase):

    def test_normal_names(self):
        names = [
            "/standard.opf", "/navigation-documents.xhtml", "/xhtml/p-001.xhtml",
            "/image/i-001.jpg", "/fonts/x.ttf", "/style/book-style.css", "/image/a..b.jpg"]
        self.assertEqual(
            sorted(zip_names(names)),
            sorted(["mimetype", "META-INF/container.xml"] + ["item" + n for n in names]))

    def test_unsafe_names_raise(self):
        for name in [
                "/image/../../../evil.jpg", "/./x.jpg", "/image/..", "/image\\..\\evil.jpg",
                "/C:/x.jpg"]:
            with self.subTest(name=name):
                with self.assertRaisesRegex(Exception, "Unsafe EPUB entry name"):
                    zip_names(["/standard.opf", name])


if __name__ == "__main__":
    unittest.main()
