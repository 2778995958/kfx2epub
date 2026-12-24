"""CLI_CONTRACT.md section 9: the contract tests that need no real book."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "convert_kfx2epub.py"
DRM_BYTES = b"\xeaDRMION\xee" + bytes(64)
TIMEOUT = 60  # generous for slow CI runners; a command waiting for input fails here


class CliTestCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name).resolve()

    def run_cli(self, *args, script=SCRIPT):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        env.pop("KFX2EPUB_VERBOSE", None)
        return subprocess.run(
            [sys.executable, str(script), *map(str, args)],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=TIMEOUT,
            cwd=str(self.tmp), env=env)

    def make_file(self, name, data):
        path = self.tmp / name
        path.write_bytes(data)
        return path

    def assert_exit(self, result, code):
        self.assertEqual(
            result.returncode, code,
            result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))

    def json_line(self, result):
        out = result.stdout
        self.assertTrue(out.endswith(b"\n"), out)
        self.assertEqual(out.count(b"\n"), 1, out)
        self.assertNotIn(b"\r", out)
        return json.loads(out.decode("utf-8"))

    def assert_error(self, result, exit_code, code):
        self.assert_exit(result, exit_code)
        value = self.json_line(result)
        self.assertIs(value["ok"], False)
        self.assertEqual(value["exit"], exit_code)
        self.assertEqual(value["code"], code)


class QueryTests(CliTestCase):
    def test_api_version(self):  # 2
        result = self.run_cli("--api-version")
        self.assert_exit(result, 0)
        self.assertEqual(result.stdout, b"1\n")

    def test_version_json(self):  # 8
        result = self.run_cli("version", "--json")
        self.assert_exit(result, 0)
        value = self.json_line(result)
        self.assertLessEqual(
            {"api", "tool", "version", "commit", "runtime", "platform"}, set(value))
        self.assertEqual(value["api"], 1)

    def test_capabilities(self):  # 8
        result = self.run_cli("capabilities")
        self.assert_exit(result, 0)
        value = self.json_line(result)
        self.assertLessEqual(
            {"api", "input_formats", "output_formats", "probe", "progress_ndjson",
             "reproducible", "pdf_backed", "dictionary", "drm", "max_input_bytes",
             "platform"}, set(value))
        self.assertEqual(value["api"], 1)
        self.assertIs(value["progress_ndjson"], False)


class InputErrorTests(CliTestCase):
    def probe(self, path):
        return self.run_cli("probe", path, "--json")

    def test_not_kfx_text_file(self):  # 8
        path = self.make_file("notes.txt", b"plain text, not a book\n")
        self.assert_error(self.probe(path), 10, "INPUT_NOT_KFX")

    def test_missing_file(self):
        self.assert_error(self.probe(self.tmp / "missing.kfx"), 10, "INPUT_NOT_FOUND")

    def test_empty_file(self):
        self.assert_error(self.probe(self.make_file("empty.kfx", b"")), 10, "INPUT_EMPTY")

    def test_directory(self):
        self.assert_error(self.probe(self.tmp), 10, "INPUT_NOT_KFX")

    def test_zip_without_kfx_content(self):
        path = self.tmp / "other.kfx-zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("readme.txt", "nothing to see")
        self.assert_error(self.probe(path), 10, "INPUT_NOT_KFX")

    def test_corrupt_zip(self):  # 15 (KFX-ZIP only)
        path = self.make_file("broken.kfx-zip", b"PK\x03\x04" + b"garbage" * 20)
        self.assert_error(self.probe(path), 13, "CORRUPT_INPUT")


class UsageTests(CliTestCase):
    def test_convert_without_out(self):
        path = self.make_file("x.kfx", DRM_BYTES)
        self.assert_exit(self.run_cli("convert", path), 2)

    def test_convert_bad_format(self):
        path = self.make_file("x.kfx", DRM_BYTES)
        result = self.run_cli("convert", path, "--out", self.tmp / "x.epub", "--format", "bogus")
        self.assert_exit(result, 2)

    def test_progress_ndjson_rejected(self):  # 23
        path = self.make_file("x.kfx", DRM_BYTES)
        out = self.tmp / "x.epub"
        args = ("convert", path, "--out", out, "--progress=ndjson")
        self.assert_exit(self.run_cli(*args), 2)
        self.assert_error(self.run_cli(*args, "--json"), 2, "USAGE_ERROR")
        self.assertFalse(out.exists())


class DrmTests(CliTestCase):
    def test_probe_reports_drm(self):  # 4
        path = self.make_file("x.kfx", DRM_BYTES)
        result = self.run_cli("probe", path, "--json")
        self.assert_exit(result, 0)
        value = self.json_line(result)
        self.assertIs(value["ok"], True)
        self.assertIs(value["drm"], True)
        self.assertEqual(os.listdir(self.tmp), ["x.kfx"])

    def test_convert_rejects_drm_and_leaves_nothing(self):  # 7
        path = self.make_file("x.kfx", DRM_BYTES)
        out_dir = self.tmp / "out"
        out_dir.mkdir()
        result = self.run_cli("convert", path, "--out", out_dir / "x.epub", "--json")
        self.assert_error(result, 12, "DRM_PROTECTED")
        self.assertEqual(os.listdir(out_dir), [])  # no target, no .part


class LegacyBatchTests(CliTestCase):
    """Legacy batch reads and writes next to the script, so run a copy of it."""

    def setUp(self):
        super().setUp()
        self.app = self.tmp / "app"
        self.app.mkdir()
        self.script = self.app / SCRIPT.name
        shutil.copy(SCRIPT, self.script)
        shutil.copytree(ROOT / "kfxlib", self.app / "kfxlib",
                        ignore=shutil.ignore_patterns("__pycache__"))

    def run_batch(self, *args):
        return self.run_cli(*args, script=self.script)

    def test_usage_errors(self):  # 1
        for args in (("--no-such-option",), ("one", "two", "three")):
            with self.subTest(args=args):
                result = self.run_batch(*args)
                self.assert_exit(result, 2)
                self.assertNotIn(b"{", result.stdout)

    def test_no_arguments_scans_top_level_only(self):  # 21
        nested = self.app / "archived_kfx" / "nested"
        nested.mkdir(parents=True)
        (nested / "x.kfx").write_bytes(DRM_BYTES)
        result = self.run_batch()
        self.assert_exit(result, 1)
        self.assertIn("top level only", result.stdout.decode("utf-8"))
        self.assertNotIn(b"Traceback", result.stderr)

    def test_folder_named_like_a_subcommand(self):  # 22
        folder = self.tmp / "convert"
        folder.mkdir()
        result = self.run_batch(folder)
        self.assert_exit(result, 1)
        self.assertIn("no .kfx-zip or .kfx files were found", result.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
