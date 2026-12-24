import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import convert_kfx2epub_fast as fast

SCRIPT = str(ROOT / "convert_kfx2epub_fast.py")
NAME = "[Author] Title.epub"


class WriteUniqueOutputFileTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)

    def write(self, data):
        return fast.write_unique_output_file(self.out, NAME, data)

    def test_same_name_goes_to_dupname_folders(self):
        paths = [self.write(data) for data in (b"one", b"two", b"three")]

        self.assertEqual(
            paths,
            [self.out / NAME, self.out / "dupname1" / NAME, self.out / "dupname2" / NAME],
        )
        self.assertEqual([p.read_bytes() for p in paths], [b"one", b"two", b"three"])

    def test_freed_dupname_slot_is_reused(self):
        for data in (b"one", b"two", b"three"):
            self.write(data)
        (self.out / "dupname1" / NAME).unlink()

        self.assertEqual(self.write(b"four"), self.out / "dupname1" / NAME)
        self.assertEqual((self.out / "dupname2" / NAME).read_bytes(), b"three")

    def test_failed_write_leaves_no_partial_file(self):
        real_open = open

        def failing_open(path, mode):
            f = real_open(path, mode)
            f.write = mock.Mock(side_effect=OSError("disk full"))
            return f

        with mock.patch.object(fast, "open", failing_open, create=True):
            with self.assertRaises(OSError):
                self.write(b"data")

        self.assertFalse((self.out / NAME).exists())


class FastBatchCliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.input = self.tmp / "in"
        self.input.mkdir()
        self.output = self.tmp / "out"

    def run_cli(self, input_path, *extra):
        return subprocess.run(
            [sys.executable, SCRIPT, str(input_path), str(self.output), *extra],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )

    def test_failed_book_exits_1(self):
        (self.input / "bad.kfx").write_bytes(b"CONT" + b"x" * 23)

        result = self.run_cli(self.input, "-w", "1")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("0 succeeded, 1 failed", result.stdout)

    def test_missing_input_exits_1(self):
        result = self.run_cli(self.tmp / "missing")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_empty_folder_exits_1(self):
        result = self.run_cli(self.input)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_non_positive_workers_is_usage_error(self):
        for workers in ("0", "-1"):
            with self.subTest(workers=workers):
                result = self.run_cli(self.input, "-w", workers)

                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
