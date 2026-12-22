import json
import unittest

from radar.collect import collect, parse, within

RSS = b"""<?xml version="1.0"?><rss><channel><item><title>A &amp; B</title><link>https://e.com/1</link>
<pubDate>Tue, 22 Dec 2026 01:00:00 GMT</pubDate><description>&lt;p&gt;Hello &lt;b&gt;x&lt;/b&gt;&lt;/p&gt;</description></item></channel></rss>"""
ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Paper
 one</title><id>x</id><link rel="alternate" href="https://arxiv.org/abs/2612.00001v1"/>
<published>2026-12-21T10:00:00Z</published><summary>S</summary></entry></feed>"""
SRC = {"id": "s", "slot": "tools", "kind": "feed", "url": "https://e.com/feed"}


class Parse(unittest.TestCase):
    def test_rss_is_plain_text(self):
        got = parse("feed", RSS, SRC)[0]
        self.assertEqual((got["title"], got["url"], got["summary"]), ("A & B", "https://e.com/1", "Hello x"))
        self.assertEqual(got["published"], "2026-12-22T01:00:00+00:00")

    def test_atom(self):
        got = parse("feed", ATOM, SRC)[0]
        self.assertEqual((got["title"], got["url"]), ("Paper one", "https://arxiv.org/abs/2612.00001v1"))

    def test_atom_content_is_used_when_there_is_no_summary(self):
        body = ATOM.replace(b"<summary>S</summary>", b"<content>Notes</content>")
        self.assertEqual(parse("feed", body, SRC)[0]["summary"], "Notes")

    def test_hugging_face(self):
        papers = json.dumps([{"paper": {"id": "2612.1", "title": "T", "summary": "S", "upvotes": 4,
                                        "publishedAt": "2026-12-21T00:00:00.000Z"}}]).encode()
        self.assertEqual(parse("hf_papers", papers, SRC)[0]["url"], "https://huggingface.co/papers/2612.1")
        models = json.dumps([{"id": "a/b", "likes": 3, "downloads": 9,
                              "createdAt": "2026-12-21T00:00:00.000Z"}]).encode()
        self.assertEqual(parse("hf_models", models, SRC)[0]["url"], "https://huggingface.co/a/b")

    def test_hacker_news_keeps_popular_stories_with_links(self):
        rows = [{"type": "story", "title": "T", "url": "https://e.com/x", "score": 90, "time": 1797900000},
                {"type": "story", "title": "Low", "url": "https://e.com/y", "score": 5, "time": 1797900000},
                {"type": "story", "title": "Ask", "score": 500, "time": 1797900000}, None]
        self.assertEqual([r["title"] for r in parse("hn", json.dumps(rows).encode(), SRC)], ["T"])

    def test_doctype_is_refused(self):
        with self.assertRaises(ValueError):
            parse("feed", b"<!DOCTYPE x [<!ENTITY a 'b'>]>" + RSS, SRC)


class Collect(unittest.TestCase):
    def test_broken_and_missing_feeds_are_reported_and_the_rest_continue(self):
        bodies = {"https://e.com/feed": RSS, "https://e.com/broken": b"<rss><chan", "https://e.com/down": None}
        sources = [dict(SRC, id=u[-4:], url=u) for u in bodies]
        log = {}

        def fetch(url, log):
            log[url] = {"ok": bodies[url] is not None, "error": "HTTP 500"}
            return bodies[url]

        result = collect(sources, log, set(), "2026-12-22", fetch)
        self.assertEqual(len(result["candidates"]), 1)
        self.assertEqual(sorted(f["id"] for f in result["failures"]), ["down", "oken"])

    def test_seen_stories_are_dropped(self):
        result = collect([SRC], {}, {"https://e.com/1"}, "2026-12-22", lambda u, l: RSS)
        self.assertEqual(result["candidates"], [])

    def test_a_failed_request_is_retried_once(self):
        calls = []

        def fetch(url, log):
            calls.append(url)
            return RSS if len(calls) == 2 else None

        self.assertEqual(len(collect([SRC], {}, set(), "2026-12-22", fetch)["candidates"]), 1)

    def test_window(self):
        self.assertTrue(within("2026-12-20T00:00:00+00:00", "2026-12-22", 4))
        self.assertFalse(within("2026-12-01T00:00:00+00:00", "2026-12-22", 4))
        self.assertTrue(within("", "2026-12-22", 4))


if __name__ == "__main__":
    unittest.main()
