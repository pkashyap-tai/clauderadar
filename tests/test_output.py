import json
import subprocess
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from radar.publish import check_paths, publish
from radar.render import movements, render, script_safe


def day(when, items=()):
    return {"date": when, "status": "complete", "headline": "h", "urgent": [], "items": list(items), "followups": []}


class Render(unittest.TestCase):
    def test_data_cannot_break_out_of_the_script(self):
        text = script_safe({"t": "</script><img src=x onerror=alert(1)>\u2028"})
        self.assertNotIn("<", text)
        self.assertEqual(json.loads(text)["t"], "</script><img src=x onerror=alert(1)>\u2028")

    def test_older_days_move_to_monthly_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ("data/days", "data/weekly", "docs"):
                (root / folder).mkdir(parents=True)
            for n in range(65):
                when = (date(2026, 1, 1) + timedelta(days=n)).isoformat()
                (root / f"data/days/{when}.json").write_text(json.dumps(day(when)))
            render(root)
            self.assertEqual(len(json.loads((root / "docs/archive/2026-01.json").read_text())), 5)
            page = (root / "docs/index.html").read_text()
            self.assertIn("2026-03-06", page)
            self.assertNotIn("__RADAR_DATA__", page)

    def test_movements(self):
        a = {"id": "a", "title": "T", "verdict": "assess"}
        b = {"id": "b", "title": "T", "verdict": "trial", "supersedes": "a"}
        got = movements([day("2026-12-10", [a]), day("2026-12-20", [b])], "2026-12-20")
        self.assertEqual([(m["from"], m["to"]) for m in got], [("assess", "trial")])


class Publish(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.remote, self.one, self.two = base / "r.git", base / "one", base / "two"
        self.run_git(base, "init", "-q", "--bare", "-b", "main", str(self.remote))
        self.clone(self.one)
        (self.one / "README.md").write_text("x")
        self.run_git(self.one, "add", ".")
        self.run_git(self.one, "commit", "-qm", "start")
        self.run_git(self.one, "push", "-q", "origin", "HEAD:main")
        self.clone(self.two)

    def run_git(self, cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout

    def clone(self, where):
        self.run_git(where.parent, "clone", "-q", str(self.remote), str(where))
        self.run_git(where, "checkout", "-qB", "main")
        for key, value in (("user.name", "t"), ("user.email", "t@example.com"), ("commit.gpgsign", "false")):
            self.run_git(where, "config", key, value)

    def put(self, clone, name):
        path = clone / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name)

    def test_only_output_paths(self):
        self.assertEqual(check_paths(["data/days/x.json", "docs/index.html", "docs/archive/a.json"]), [])
        bad = ["radar/x.py", ".github/workflows/x.yml", "docs/superpowers/x.md", "data/../RUNBOOK.md"]
        self.assertEqual(check_paths(bad), bad)

    def test_refuses_other_files(self):
        self.put(self.one, "RUNBOOK.md")
        with self.assertRaises(RuntimeError):
            publish(self.one, "m", 0)

    def test_recovers_when_main_moved(self):
        self.put(self.two, "data/other.json")
        self.assertTrue(publish(self.two, "other", 0))
        self.put(self.one, "data/mine.json")
        self.assertTrue(publish(self.one, "mine", 0))
        files = self.run_git(self.remote, "ls-tree", "-r", "--name-only", "main")
        self.assertIn("data/other.json", files)
        self.assertIn("data/mine.json", files)

    def test_nothing_to_publish(self):
        self.assertFalse(publish(self.one, "m", 0))


if __name__ == "__main__":
    unittest.main()
