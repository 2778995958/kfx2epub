import datetime
import os
import sys
import unittest
import warnings
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kfxlib.yj_to_epub import KFX_EPUB


class StubBook:
    datafile = None


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


class SourceModifiedTimeTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("KFX2EPUB_MODIFIED_TIME", None)
        os.environ.pop("KFX2EPUB_REPRODUCIBLE", None)

    def test_current_time_is_naive_utc_without_warning(self):
        tolerance = datetime.timedelta(seconds=5)
        before = utc_now()
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            result = KFX_EPUB.get_source_modified_time(StubBook())
        after = utc_now()

        self.assertIsNone(result.tzinfo)
        self.assertGreaterEqual(result, before - tolerance)
        self.assertLessEqual(result, after + tolerance)

    def test_reproducible_mode(self):
        os.environ["KFX2EPUB_REPRODUCIBLE"] = "1"
        self.assertEqual(KFX_EPUB.get_source_modified_time(StubBook()),
                         datetime.datetime(1980, 1, 1))

    def test_modified_time_override(self):
        os.environ["KFX2EPUB_MODIFIED_TIME"] = "2020-01-02T03:04:05Z"
        self.assertEqual(KFX_EPUB.get_source_modified_time(StubBook()),
                         datetime.datetime(2020, 1, 2, 3, 4, 5))


if __name__ == "__main__":
    unittest.main()
