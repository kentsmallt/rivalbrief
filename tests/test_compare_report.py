import csv
import io
import json
import unittest
from pathlib import Path

from rivalbrief.compare import battlecard, compare, keywords
from rivalbrief.extract import profile_markdown
from rivalbrief.report import to_csv, to_html, to_json, to_markdown

FX = Path(__file__).parent / "fixtures"


def prof(name, url):
    return profile_markdown((FX / name).read_text(encoding="utf-8"), url=url)


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.you = prof("you.md", "https://tasklane.example")
        self.a = prof("comp_a.md", "https://flowboard.example")
        self.b = prof("comp_b.md", "https://kanvana.example")
        self.c = compare(self.you, [self.a, self.b])

    def test_rows(self):
        self.assertEqual(len(self.c.rows), 3)
        self.assertEqual(self.c.rows[0]["name"], "tasklane.example")

    def test_expected_gaps(self):
        text = " ".join(self.c.gaps)
        self.assertIn("no public USD price", text)
        self.assertIn("free tier", text)
        self.assertIn("social proof", text)
        self.assertIn("zapier", text)

    def test_advantage(self):
        self.assertTrue(any("github" in a for a in self.c.advantages))

    def test_keywords(self):
        ks = dict(keywords(self.a))
        self.assertIn("agencies", ks)
        self.assertNotIn("built", ks)

    def test_battlecard(self):
        b = battlecard(self.you, self.a)
        self.assertEqual(b["competitor"], "flowboard.example")
        self.assertTrue(any("free tier" in w for w in b["watch_outs"]))
        self.assertEqual(len(b["discovery_questions"]), 3)

    def test_price_advantage(self):
        cheap = profile_markdown("# Me\n\nPlans from $5/mo. Start free.", url="https://me.example")
        c = compare(cheap, [self.a])
        self.assertTrue(any("undercuts" in a for a in c.advantages))


class ReportTests(unittest.TestCase):
    def setUp(self):
        you = prof("you.md", "https://tasklane.example")
        self.c = compare(you, [prof("comp_a.md", "https://flowboard.example")])

    def test_markdown(self):
        md = to_markdown(self.c, generated_at="2026-12-25 00:00 UTC")
        for s in ["# RivalBrief", "## Snapshot", "## Gaps to fix", "## Battlecards", "vs flowboard.example", "2026-12-25 00:00 UTC"]:
            self.assertIn(s, md)

    def test_json(self):
        d = json.loads(to_json(self.c))
        self.assertEqual(d["you"]["domain"], "tasklane.example")
        self.assertEqual(len(d["battlecards"]), 1)

    def test_csv(self):
        rows = list(csv.reader(io.StringIO(to_csv(self.c))))
        self.assertEqual(rows[0][0], "role")
        self.assertEqual(rows[1][0], "you")
        self.assertEqual(len(rows), 3)

    def test_html_escapes(self):
        evil = profile_markdown("# <script>alert(1)</script>\n\nHello there friends of the web.", url="https://evil.example")
        c = compare(evil, [prof("comp_a.md", "https://flowboard.example")])
        h = to_html(c)
        self.assertNotIn("<script>alert", h)
        self.assertNotIn("<script", h.split("<body>")[1])
        # also verify the renderer itself escapes raw HTML if it ever reaches it
        from rivalbrief.report import _md_to_html
        self.assertIn("&lt;script&gt;", _md_to_html("# <script>alert(1)</script>"))
        self.assertIn("<table>", h)


if __name__ == "__main__":
    unittest.main()
