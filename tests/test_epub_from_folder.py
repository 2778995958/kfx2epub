import datetime
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kfxlib.utilities import DataFile
from kfxlib.yj_to_epub import KFX_EPUB


class StubBook:
    def __init__(self, path):
        self.datafile = DataFile(str(path))


class EpubFromFolderTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("KFX2EPUB_MODIFIED_TIME", None)
        os.environ["KFX2EPUB_REPRODUCIBLE"] = "1"
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_folder_uses_the_fallback_time(self):
        self.assertEqual(
            KFX_EPUB.get_source_modified_time(StubBook(self.folder)), datetime.datetime(1980, 1, 1))

    def test_zip_still_uses_its_latest_entry(self):
        path = self.folder / "book.kfx-zip"
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr(zipfile.ZipInfo("a", (2020, 1, 2, 3, 4, 6)), b"a")
            zf.writestr(zipfile.ZipInfo("b", (2021, 1, 2, 3, 4, 6)), b"b")
        self.assertEqual(
            KFX_EPUB.get_source_modified_time(StubBook(path)), datetime.datetime(2021, 1, 2, 3, 4, 6))


if __name__ == "__main__":
    unittest.main()
