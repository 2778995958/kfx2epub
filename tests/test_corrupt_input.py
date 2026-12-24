import io
import json
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

SCRIPT = str(Path(__file__).resolve().parents[1] / "convert_kfx2epub.py")

# Fixed, non-zero filler so the tests are deterministic.
FILLER = bytes((i * 37 + 11) % 256 for i in range(300))
DRM_BYTES = b"\xeaDRMION\xee" + b"\0" * 64


def zip_bytes(name, data):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(name, data)
    return buffer.getvalue()


def container_with_info(info):
    return b"CONT" + struct.pack("<HIII", 2, 18 + len(info), 18, len(info)) + info


CORRUPT_FILES = {
    "empty_info.kfx": b"CONT" + struct.pack("<HI", 2, 18) + b"\0" * 8,
    "zero_offsets.kfx": b"CONT" + struct.pack("<HIII", 2, 18, 0, 0) + FILLER[:200],
    "bad_version.kfx": b"CONT" + b"x" * 23,
    "truncated.kfx-zip": zip_bytes("book.kfx", b"CONT" + struct.pack("<H", 2) + FILLER),
    "short.kfx": b"CONT\x02\x00",
    "bad_ion_signature.kfx": container_with_info(b"abcdefgh"),
    "bad_bool.kfx": container_with_info(b"\xe0\x01\x00\xea\x12"),
    "bad_float.kfx": container_with_info(b"\xe0\x01\x00\xea\x43abc"),
    "no_value.kfx": container_with_info(b"\xe0\x01\x00\xea"),
    "garbage.kfx-zip": b"PK\x03\x04" + FILLER,
}


class CorruptInputTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def write(self, name, data):
        path = self.directory / name
        path.write_bytes(data)
        return path

    def run_cli(self, *args):
        process = subprocess.run(
            [sys.executable, SCRIPT, *args], stdin=subprocess.DEVNULL,
            capture_output=True, timeout=60, cwd=str(self.directory))
        return process.returncode, json.loads(process.stdout.decode("utf-8"))

    def assert_fails(self, command, path, code, exit_code):
        out_dir = self.directory / "out"
        out_dir.mkdir(exist_ok=True)
        args = [command, str(path), "--json"]
        if command == "convert":
            args += ["--out", str(out_dir / "o.epub")]
        returncode, result = self.run_cli(*args)
        self.assertEqual((returncode, result["code"]), (exit_code, code))
        self.assertFalse(result["ok"])
        self.assertEqual(result["exit"], returncode)
        # Neither the output nor a temporary .part file may be left behind.
        self.assertEqual(list(out_dir.iterdir()), [])
        self.assertEqual(list(self.directory.rglob("*.part")), [])

    def test_corrupt_containers(self):
        for name, data in CORRUPT_FILES.items():
            path = self.write(name, data)
            for command in ("probe", "convert"):
                with self.subTest(name=name, command=command):
                    self.assert_fails(command, path, "CORRUPT_INPUT", 13)

    def test_not_kfx(self):
        files = {
            "text.txt": b"just some plain text\n",
            "text.kfx": b"just some plain text\n",
            "no_book.kfx-zip": zip_bytes("readme.txt", b"nothing here"),
        }
        for name, data in files.items():
            path = self.write(name, data)
            for command in ("probe", "convert"):
                with self.subTest(name=name, command=command):
                    self.assert_fails(command, path, "INPUT_NOT_KFX", 10)

    def test_drm(self):
        path = self.write("drm.kfx", DRM_BYTES)
        returncode, result = self.run_cli("probe", str(path), "--json")
        self.assertEqual((returncode, result["ok"], result["drm"]), (0, True, True))
        self.assert_fails("convert", path, "DRM_PROTECTED", 12)


if __name__ == "__main__":
    unittest.main()
