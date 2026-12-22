import copy
import unittest

from radar.history import find_repeat
from radar.model import canonical_url
from radar.validate import check_day, check_item, keep_valid

LOG = {"https://example.com/a": {"ok": True}, "https://example.com/bad": {"ok": False}}


def item(**over):
    base = {
        "id": "2026-12-22-1", "story_key": "tool-x-2-0", "title": "Tool X 2.0",
        "slot": "tools", "stages": ["deployment"], "verdict": "trial",
        "what_changed": "Version 2 is out.", "why_it_matters": "Cuts one moving part.",
        "next_step": "Try it on one service.",
        "scores": {"impact": 2, "evidence": 2, "novelty": 1, "fit": 1},
        "sources": [{"url": "https://example.com/a", "label": "Release notes", "opened_via": "script"}],
    }
    base.update(over)
    return base


def day(items, **over):
    base = {"date": "2026-12-22", "status": "complete", "headline": "A quiet day.",
            "urgent": [], "items": items, "followups": []}
    base.update(over)
    return base


class CanonicalUrl(unittest.TestCase):
    def test_tracking_slash_fragment_and_www_are_ignored(self):
        self.assertEqual(canonical_url("https://WWW.Example.com/a/?utm_source=x&b=1#top"),
                         "https://example.com/a?b=1")

    def test_each_dated_release_note_is_its_own_story(self):
        page = "https://docs.cloud.google.com/release-notes"
        self.assertNotEqual(canonical_url(page + "#December_16_2026"), canonical_url(page + "#December_21_2026"))
        self.assertEqual(canonical_url(page + "#top"), page)

    def test_arxiv_versions_and_hf_paper_pages_are_the_same_paper(self):
        want = "https://arxiv.org/abs/2612.34628"
        for url in ("https://arxiv.org/abs/2612.34628v2", "https://arxiv.org/pdf/2612.34628",
                    "https://huggingface.co/papers/2612.34628"):
            self.assertEqual(canonical_url(url), want)


class Items(unittest.TestCase):
    def test_good_item_passes(self):
        self.assertEqual(check_item(item(), LOG, []), [])

    def assertFails(self, text, **over):
        errors = check_item(item(**over), LOG, [])
        self.assertTrue(any(text in e for e in errors), errors)

    def test_each_rule(self):
        self.assertFails("slot", slot="gossip")
        self.assertFails("verdict", verdict="buy")
        self.assertFails("stages", stages=[])
        self.assertFails("stages", stages=["marketing"])
        self.assertFails("next_step", next_step="  ")
        self.assertFails("what_changed", what_changed="x" * 401)
        self.assertFails("impact", scores={"impact": 1, "evidence": 3, "novelty": 3, "fit": 3})
        self.assertFails("evidence", scores={"impact": 3, "evidence": 1, "novelty": 3, "fit": 3})
        self.assertFails("scores", scores={"impact": 3, "evidence": True, "novelty": 3, "fit": 9})
        self.assertFails("scale_note", slot="agents")
        self.assertFails("sources", sources=[])
        self.assertFails("https", sources=[{"url": "http://example.com/a", "label": "x", "opened_via": "script"}])
        self.assertFails("https", sources=[{"url": "javascript:alert(1)", "label": "x", "opened_via": "web"}])
        self.assertFails("problem", problem={"statement": "Hard", "status": "maybe"})

    def test_wrong_types_are_errors_not_crashes(self):
        for bad in (None, "text", [], {"id": 3, "sources": "x", "scores": [], "stages": "design"}):
            self.assertTrue(check_item(bad, LOG, []))

    def test_source_must_be_opened(self):
        for url in ("https://example.com/never", "https://example.com/bad"):
            self.assertFails("not opened", sources=[{"url": url, "label": "x", "opened_via": "script"}])

    def test_web_opened_source_is_allowed_but_must_say_so(self):
        src = {"url": "https://other.com/p", "label": "x", "opened_via": "web"}
        self.assertEqual(check_item(item(sources=[src]), LOG, []), [])


class Repeats(unittest.TestCase):
    past = [day([item(id="2026-12-20-1")], date="2026-12-20")]

    def test_same_story_or_same_source_is_a_repeat(self):
        self.assertEqual(find_repeat(item(), self.past), "2026-12-20-1")
        same_url = item(story_key="other", sources=[{"url": "https://example.com/a/?utm_medium=rss",
                                                     "label": "x", "opened_via": "script"}])
        self.assertEqual(find_repeat(same_url, self.past), "2026-12-20-1")

    def test_repeat_needs_a_material_change(self):
        self.assertTrue(any("repeat" in e for e in check_item(item(), LOG, self.past)))
        ok = item(supersedes="2026-12-20-1", material_change="Now generally available.")
        self.assertEqual(check_item(ok, LOG, self.past), [])


class Days(unittest.TestCase):
    def many(self, n):
        out = []
        for i in range(n):
            url = f"https://example.com/{i}"
            out.append(item(id=f"2026-12-22-{i + 1}", story_key=f"s{i}",
                            sources=[{"url": url, "label": "x", "opened_via": "web"}]))
        return out

    def test_only_three_items_may_rest_on_papers_alone(self):
        def papers(count):
            urls = [f"https://arxiv.org/abs/2612.0000{n}" for n in range(count)]
            items = [item(id=f"p{n}", story_key=f"paper-{n}", sources=[{"url": u, "label": "x", "opened_via": "script"}])
                     for n, u in enumerate(urls)]
            return check_day(day(items), {u: {"ok": True} for u in urls}, [])
        self.assertEqual(papers(3), [])
        self.assertTrue(any("papers alone" in e for e in papers(4)))

    def test_twelve_pass_thirteen_fail(self):
        self.assertEqual(check_day(day(self.many(7)), LOG, []), [])
        self.assertTrue(any("at most 12" in e for e in check_day(day(self.many(13)), LOG, [])))

    def test_duplicates_inside_the_day_fail(self):
        two = [item(), item(id="2026-12-22-2")]
        self.assertTrue(any("twice" in e for e in check_day(day(two), LOG, [])))

    def test_empty_day_is_fine_and_urgent_needs_source(self):
        self.assertEqual(check_day(day([]), LOG, []), [])
        bad = day([], urgent=[{"text": "Patch now", "sources": []}])
        self.assertTrue(check_day(bad, LOG, []))

    def test_more_than_one_followup_fails(self):
        f = {"item_id": "2026-12-20-1", "title": "t", "body": "b",
             "sources": [{"url": "https://example.com/a", "label": "x", "opened_via": "script"}]}
        self.assertEqual(check_day(day([], followups=[f]), LOG, []), [])
        self.assertTrue(check_day(day([], followups=[f, copy.deepcopy(f)]), LOG, []))

    def test_keep_valid_drops_only_bad_items(self):
        kept, dropped = keep_valid(day(self.many(1) + [item(verdict="buy")]), LOG, [])
        self.assertEqual([i["id"] for i in kept["items"]], ["2026-12-22-1"])
        self.assertEqual(len(dropped), 1)


if __name__ == "__main__":
    unittest.main()
