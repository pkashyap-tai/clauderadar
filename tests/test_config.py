import json
import unittest
from pathlib import Path

from radar.collect import PARSERS
from radar.model import SLOTS, is_https
from radar.validate import check_models

ROOT = Path(__file__).resolve().parent.parent


class Config(unittest.TestCase):
    def test_every_source_is_usable(self):
        sources = json.loads((ROOT / "config/sources.json").read_text("utf-8"))["sources"]
        self.assertEqual(len(sources), len({s["id"] for s in sources}))
        for source in sources:
            with self.subTest(source["id"]):
                self.assertIn(source["kind"], PARSERS)
                self.assertIn(source["slot"], SLOTS)
                self.assertTrue(is_https(source["url"]))

    def test_model_coverage_is_not_only_frontier(self):
        sources = json.loads((ROOT / "config/sources.json").read_text("utf-8"))["sources"]
        prefixes = {s.get("prefix") for s in sources if s["slot"] == "models"}
        self.assertLessEqual({"[Small]", "[India]"}, prefixes)

    def test_published_model_board_passes_the_rules(self):
        board = json.loads((ROOT / "data/models.json").read_text("utf-8"))
        self.assertEqual(check_models(board, {}), [])
        self.assertLessEqual({"small", "india"}, {g["id"] for g in board["groups"]})


if __name__ == "__main__":
    unittest.main()
