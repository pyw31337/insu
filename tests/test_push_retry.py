import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "ci" / "push_retry.sh"


class PushRetryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.remote = self.base / "remote.git"
        self.a = self.base / "a"
        self.b = self.base / "b"
        self.env = dict(os.environ, PUSH_RETRY_DELAY="0", GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="test",
                        GIT_AUTHOR_EMAIL="test@example.com", GIT_COMMITTER_NAME="test",
                        GIT_COMMITTER_EMAIL="test@example.com")
        self.git(self.base, "init", "--bare", "-b", "main", str(self.remote))
        self.git(self.base, "clone", str(self.remote), str(self.a))
        self.write(self.a, "data/value.json", "base\n")
        self.write(self.a, "product.html", "base\n")
        self.write(self.a, "product/one.html", "base\n")
        self.write(self.a, "scripts/insu/build_product_pages.py",
                   "from pathlib import Path\nPath('product/one.html').write_text(Path('product.html').read_text())\n")
        self.commit(self.a)
        self.git(self.a, "push", "origin", "HEAD:main")
        self.git(self.base, "clone", str(self.remote), str(self.b))

    def git(self, cwd, *args):
        return subprocess.check_output(["git", *args], cwd=cwd, env=self.env,
                                       stderr=subprocess.STDOUT, text=True).strip()

    def write(self, repo, name, value):
        p = repo / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(value)

    def commit(self, repo):
        self.git(repo, "add", ".")
        self.git(repo, "commit", "-m", "change")

    def change(self, repo, changes, push=False):
        for k, v in changes.items():
            self.write(repo, k, v)
        self.commit(repo)
        if push:
            self.git(repo, "push", "origin", "HEAD:main")

    def run_push(self, shells=True):
        args = ["bash", str(SCRIPT), "main"] + (["--product-shells"] if shells else [])
        return subprocess.run(args, cwd=self.a, env=self.env, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def final(self, name):
        return self.git(self.remote, "show", "main:" + name)

    def assert_ok(self, result):
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_direct_push(self):
        self.change(self.a, {"data/value.json": "local\n"})
        self.assert_ok(self.run_push())
        self.assertEqual(self.final("data/value.json"), "local")

    def test_nonconflicting_remote_change_and_dirty_worktree(self):
        self.change(self.b, {"remote.txt": "remote\n"}, push=True)
        self.change(self.a, {"data/value.json": "local\n"})
        self.write(self.a, "data/value.json", "dirty\n")
        self.write(self.a, "product.html", "dirty uncommitted\n")
        self.assert_ok(self.run_push())
        self.assertEqual(self.final("remote.txt"), "remote")
        self.assertEqual(self.final("data/value.json"), "local")
        self.assertEqual(self.final("product.html"), "base")
        self.assertEqual((self.a / "data/value.json").read_text(), "dirty\n")

    def test_generated_data_conflict(self):
        self.change(self.b, {"data/value.json": "remote\n", "remote.txt": "keep\n"}, push=True)
        self.change(self.a, {"data/value.json": "local\n"})
        self.assert_ok(self.run_push(shells=False))
        self.assertEqual(self.final("data/value.json"), "local")
        self.assertEqual(self.final("remote.txt"), "keep")

    def test_identical_changes(self):
        self.change(self.b, {"data/value.json": "same\n", "product/one.html": "same\n"}, push=True)
        self.change(self.a, {"data/value.json": "same\n"})
        self.assert_ok(self.run_push())
        self.assertEqual(self.final("data/value.json"), "same")

    def test_product_conflict_regenerates_from_latest_template(self):
        self.change(self.b, {"product.html": "new mobile UI\n",
                             "product/one.html": "new mobile UI\n"}, push=True)
        self.change(self.a, {"product/one.html": "old generated\n"})
        self.assert_ok(self.run_push())
        self.assertEqual(self.final("product.html"), "new mobile UI")
        self.assertEqual(self.final("product/one.html"), "new mobile UI")

    def test_unknown_conflict_fails_without_overwriting_remote(self):
        self.change(self.b, {"product.html": "remote\n"}, push=True)
        self.change(self.a, {"product.html": "local\n"})
        result = self.run_push()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.final("product.html"), "remote")

    def test_stops_after_five_attempts(self):
        count = self.base / "count"
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\necho x >> '" + str(count) + "'\nexit 1\n")
        hook.chmod(0o755)
        self.change(self.a, {"data/value.json": "local\n"})
        result = self.run_push()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(count.read_text().splitlines(), ["x"] * 5, result.stdout)


if __name__ == "__main__":
    unittest.main()
