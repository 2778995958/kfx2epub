import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import convert_kfx2epub
import convert_kfx2epub_fast

MODULES = (convert_kfx2epub, convert_kfx2epub_fast)


def size(name):
    return len(name.encode("utf-8"))


class OutputFilenameTests(unittest.TestCase):
    def build(self, author, title):
        names = [module.output_filename(author, title) for module in MODULES]
        self.assertEqual(names[0], names[1])
        return names[0]

    def test_ordinary_names_are_unchanged(self):
        for author, title in (("Jane Doe", "A Plain Title"),
                              ("山田太郎", "テスト用の本　第１巻"),
                              ("A/B", 'x\\y: z*? "q" <r> |s|'),
                              ("Unknown", "Unknown")):
            expected = convert_kfx2epub.sanitize_filename(f"[{author}] {title}") + ".epub"
            self.assertEqual(self.build(author, title), expected)

    def test_long_japanese_name_is_shortened_and_can_be_created(self):
        author, title = "あ" * 10, "い" * 80
        name = self.build(author, title)
        self.assertLessEqual(size(name), 255)
        self.assertTrue(name.startswith(f"[{author}] い"))
        self.assertTrue(name.endswith("….epub"))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, name)
            path.write_bytes(b"x")
            self.assertEqual(os.listdir(directory), [name])

    def test_limit_boundary(self):
        title = "t" * (255 - size("[a] .epub"))
        name = self.build("a", title)
        self.assertEqual(name, f"[a] {title}.epub")
        self.assertEqual(size(name), 255)
        longer = self.build("a", title + "t")
        self.assertEqual(size(longer), 255)
        self.assertTrue(longer.endswith("t….epub"))

    def test_very_long_author(self):
        name = self.build("あ" * 200, "第1巻")
        self.assertLessEqual(size(name), 255)
        self.assertTrue(name.startswith("[あ"))
        self.assertTrue(name.endswith("…] 第1巻.epub"))

        name = self.build("あ" * 200, "い" * 200)
        self.assertLessEqual(size(name), 255)
        self.assertTrue(name.startswith("[あ"))
        self.assertIn("…] い", name)
        self.assertTrue(name.endswith("….epub"))

    def test_combining_marks_stay_with_their_base(self):
        # KA + combining voiced sound mark, 6 bytes per pair
        pair = "\u304b\u3099"
        for author in ("a", "ab", "abc", "abcd", "abcde", "abcdef"):
            name = self.build(author, pair * 60)
            self.assertLessEqual(size(name), 255)
            self.assertTrue(name.endswith(pair + "….epub"), name)

    def test_control_characters_are_removed(self):
        self.assertEqual(self.build("Au\x00th\x1for", "Ti\ttle\r\n\x7f"), "[Author] Title.epub")


class TemporaryNameTests(unittest.TestCase):
    def test_write_atomic_accepts_longest_names(self):
        for name in (convert_kfx2epub.output_filename("あ" * 10, "い" * 80),
                     "t" * 250 + ".epub"):
            with tempfile.TemporaryDirectory() as directory:
                convert_kfx2epub.write_atomic(os.path.join(directory, name), b"data", False)
                self.assertEqual(os.listdir(directory), [name])


if __name__ == "__main__":
    unittest.main()
