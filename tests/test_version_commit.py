import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from convert_kfx2epub import git_commit

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "convert_kfx2epub.py"
HASH = "0123456789abcdef0123456789abcdef01234567"
OTHER = "fedcba9876543210fedcba9876543210fedcba98"


class GitCommitTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="kfx2epub-test-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_loose_branch_ref(self):
        self.write(".git/HEAD", "ref: refs/heads/main\n")
        self.write(".git/refs/heads/main", HASH + "\n")
        self.write(".git/packed-refs", f"{OTHER} refs/heads/main\n")
        self.assertEqual(git_commit(self.root), HASH[:7])

    def test_packed_refs_only(self):
        self.write(".git/HEAD", "ref: refs/heads/main\n")
        self.write(
            ".git/packed-refs",
            "# pack-refs with: peeled fully-peeled sorted\n"
            f"{OTHER} refs/heads/main-2\n"
            f"{HASH} refs/heads/main\n"
            f"^{OTHER}\n",
        )
        self.assertEqual(git_commit(self.root), HASH[:7])

    def test_detached_head(self):
        for value in (HASH, HASH + HASH[:24]):
            self.write(".git/HEAD", value + "\n")
            self.assertEqual(git_commit(self.root), value[:7])

    def test_linked_worktree(self):
        self.write("app/.git", "gitdir: ../main/.git/worktrees/app\n")
        self.write("main/.git/worktrees/app/HEAD", "ref: refs/heads/topic\n")
        self.write("main/.git/worktrees/app/commondir", "../..\n")
        self.write("main/.git/refs/heads/topic", HASH + "\n")
        self.assertEqual(git_commit(self.root / "app"), HASH[:7])
        (self.root / "main/.git/refs/heads/topic").unlink()
        self.write("main/.git/packed-refs", f"{OTHER} refs/heads/topic\n")
        self.assertEqual(git_commit(self.root / "app"), OTHER[:7])

    def test_missing_git(self):
        self.assertIsNone(git_commit(self.root))

    def test_garbage_head(self):
        for value in ("", "garbage\n", "ref: refs/heads/absent\n", "ref: ../outside\n", HASH[:12]):
            self.write(".git/HEAD", value)
            self.assertIsNone(git_commit(self.root), repr(value))
        (self.root / ".git/HEAD").write_bytes(b"\xff\xfe\x00")
        self.assertIsNone(git_commit(self.root))

    def test_non_hex_ref(self):
        self.write(".git/HEAD", "ref: refs/heads/main\n")
        self.write(".git/refs/heads/main", "z" * 40 + "\n")
        self.assertIsNone(git_commit(self.root))

    def test_bad_git_file(self):
        self.write(".git", "not a gitdir line\n")
        self.assertIsNone(git_commit(self.root))


class VersionCommandTest(unittest.TestCase):
    def test_version_json(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "version", "--json"],
            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 1)
        commit = json.loads(result.stdout)["commit"]
        if commit is not None:
            self.assertRegex(commit, r"\A[0-9a-f]{7}\Z")

        git = shutil.which("git")
        if git and (REPO / ".git").exists():
            head = subprocess.run(
                [git, "rev-parse", "--short=7", "HEAD"], cwd=REPO,
                stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=60,
            )
            if head.returncode == 0:
                self.assertIsNotNone(commit)
                # git lengthens the short hash when 7 characters are ambiguous
                self.assertEqual(head.stdout.strip()[:7], commit)


if __name__ == "__main__":
    unittest.main()
