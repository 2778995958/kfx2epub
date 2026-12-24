import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

SCRIPT = Path(__file__).resolve().parents[1] / "convert_kfx2epub.py"


class BatchWorkersTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.missing = str(self.root / "missing")
        self.out = str(self.root / "out")
        self.empty = self.root / "empty"
        self.empty.mkdir()

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            cwd=self.root,
            timeout=60,
        )

    def assert_input_not_found(self, *args):
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("input path not found", result.stdout)

    def assert_usage_error(self, *args):
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("-w/--workers", result.stderr)
        self.assertFalse(Path(self.out).exists())

    def test_workers_accepted(self):
        for option in (["-w", "2"], ["--workers", "2"], ["-w2"], ["--workers=2"]):
            with self.subTest(option=option):
                self.assert_input_not_found(*option, self.missing, self.out)

    def test_workers_after_positionals(self):
        self.assert_input_not_found(self.missing, self.out, "-w", "2")

    def test_workers_with_empty_dir(self):
        result = self.run_cli("-w", "2", str(self.empty), self.out)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("no .kfx-zip or .kfx files were found", result.stdout)

    def test_invalid_values(self):
        for value in ("0", "-1", "abc", "1.5"):
            with self.subTest(value=value):
                self.assert_usage_error("-w", value, self.missing, self.out)

    def test_missing_value(self):
        self.assert_usage_error(self.missing, self.out, "-w")

    def test_reserved_word_as_value_is_not_a_subcommand(self):
        self.assert_usage_error("-w", "convert", self.missing, self.out)

    def test_without_workers(self):
        self.assert_input_not_found(self.missing, self.out)


if __name__ == "__main__":
    unittest.main()
