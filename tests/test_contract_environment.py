import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SCRIPT = str(ROOT / "convert_kfx2epub.py")


def child_env(**extra):
    env = dict(os.environ)
    env.pop("KFX2EPUB_VERBOSE", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.update(extra)
    return env


class VerboseEnvironmentTest(unittest.TestCase):
    def probe_detail(self, *options, **env):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.kfx"
            bad.write_bytes(b"CONT" + b"x" * 23)
            result = subprocess.run(
                [sys.executable, SCRIPT, "probe", str(bad), *options],
                stdin=subprocess.DEVNULL, capture_output=True, env=child_env(**env),
                cwd=tmp, timeout=60)
        value = json.loads(result.stdout.decode("utf-8"))
        self.assertFalse(value["ok"])
        return value["detail"]

    def test_variable_set_to_one_fills_detail(self):
        self.assertIsInstance(self.probe_detail(KFX2EPUB_VERBOSE="1"), str)

    def test_variable_unset_leaves_detail_null(self):
        self.assertIsNone(self.probe_detail())

    def test_other_value_leaves_detail_null(self):
        self.assertIsNone(self.probe_detail(KFX2EPUB_VERBOSE="0"))

    def test_verbose_option_fills_detail(self):
        self.assertIsInstance(self.probe_detail("--verbose"), str)


class TempDirectoryTest(unittest.TestCase):
    def test_prefix_location_and_cleanup(self):
        code = (
            "import json, sys, tempfile\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "from kfxlib.utilities import tempdir\n"
            "print(json.dumps([tempdir(), tempfile.gettempdir()]))\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", code, str(ROOT)],
            stdin=subprocess.DEVNULL, capture_output=True, env=child_env(),
            timeout=60, check=True)
        path, system_temp = json.loads(result.stdout.decode("utf-8").splitlines()[-1])
        self.assertTrue(os.path.basename(path).startswith("kfx2epub-"), path)
        self.assertEqual(os.path.dirname(path), system_temp)
        self.assertFalse(os.path.exists(path))


if __name__ == "__main__":
    unittest.main()
