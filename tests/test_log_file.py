import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

SCRIPT = Path(__file__).resolve().parents[1] / "convert_kfx2epub.py"


class LogFileQuietTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        (self.dir / "bad.kfx").write_bytes(b"CONT" + b"x" * 23)
        self.log = self.dir / "log.txt"

    def run_convert(self, *options):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "convert", "bad.kfx", "--out", "o.epub", *options],
            cwd=str(self.dir), stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        self.assertNotEqual(result.returncode, 0)
        return result

    def read_log(self):
        data = self.log.read_bytes()
        self.assertTrue(data)
        self.assertNotIn(b"\r", data)
        return data.decode("utf-8")

    def test_quiet_with_log_file(self):
        result = self.run_convert("--quiet", "--log-file", "log.txt")
        self.assertEqual(result.stderr, b"")
        self.assertEqual(result.stdout, b"")
        self.assertIn("❌", self.read_log())

    def test_quiet_only(self):
        result = self.run_convert("--quiet")
        self.assertEqual(result.stderr, b"")
        self.assertFalse(self.log.exists())

    def test_log_file_only(self):
        result = self.run_convert("--log-file", "log.txt")
        log = self.read_log()
        self.assertIn("❌", log)
        self.assertEqual(result.stderr.decode("utf-8").replace("\r\n", "\n"), log)

    def test_neither(self):
        result = self.run_convert()
        self.assertIn("❌", result.stderr.decode("utf-8"))
        self.assertFalse(self.log.exists())

    def test_quiet_log_file_matches_console_output(self):
        for extra in ((), ("--verbose",)):
            with self.subTest(extra=extra):
                self.run_convert("--log-file", "log.txt", *extra)
                loud = self.read_log()
                self.run_convert("--quiet", "--log-file", "log.txt", *extra)
                self.assertEqual(self.read_log(), loud)

    def test_json_stdout_is_one_line(self):
        for options in (("--quiet", "--log-file", "log.txt"), ("--quiet",),
                        ("--log-file", "log.txt"), ()):
            with self.subTest(options=options):
                result = self.run_convert("--json", *options)
                lines = result.stdout.decode("utf-8").splitlines()
                self.assertEqual(len(lines), 1)
                self.assertFalse(json.loads(lines[0])["ok"])
                if "--quiet" in options:
                    self.assertEqual(result.stderr, b"")


if __name__ == "__main__":
    unittest.main()
