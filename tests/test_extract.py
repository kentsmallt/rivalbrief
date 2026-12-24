import unittest
from pathlib import Path

from rivalbrief.extract import extract_prices, extract_ctas, profile_markdown

FX = Path(__file__).parent / "fixtures"


def read(name):
    return (FX / name).read_text(encoding="utf-8")


class PriceTests(unittest.TestCase):
    def test_dollar_month(self):
        ps = extract_prices("Pro is $12/month per user and Business $29/mo")
        self.assertEqual([(p.amount, p.currency) for p in ps][:2], [(12.0, "USD"), (29.0, "USD")])
        self.assertEqual(ps[0].period, "mo")

    def test_euro_and_commas(self):
        ps = extract_prices("Plus costs €9 per month. Enterprise $1,200/yr.")
        self.assertIn((9.0, "EUR"), [(p.amount, p.currency) for p in ps])
        self.assertIn(1200.0, [p.amount for p in ps])

    def test_currency_suffix(self):
        ps = extract_prices("Only 49 USD per year")
        self.assertEqual(ps[0].currency, "USD")
        self.assertEqual(ps[0].period, "year")

    def test_no_prices(self):
        self.assertEqual(extract_prices("No pricing here, version 2 released"), [])


class CtaTests(unittest.TestCase):
    def test_links_detected_without_concatenation(self):
        ctas = extract_ctas(read("comp_a.md"))
        self.assertIn("Start free trial", ctas)
        self.assertIn("Book a demo", ctas)
        self.assertNotIn("Start free trial Book a demo", ctas)


class ProfileTests(unittest.TestCase):
    def test_you_profile(self):
        p = profile_markdown(read("you.md"), url="https://tasklane.example")
        self.assertEqual(p.domain, "tasklane.example")
        self.assertEqual(p.headline, "Tasklane")
        self.assertIn("Get started", p.ctas)
        self.assertFalse(p.free_tier)
        self.assertEqual(p.prices, [])
        self.assertIn("slack", p.integrations)
        self.assertEqual(p.links_internal, 1)

    def test_competitor_profile(self):
        p = profile_markdown(read("comp_a.md"), url="https://www.flowboard.example/pricing")
        self.assertEqual(p.domain, "flowboard.example")
        self.assertTrue(p.free_tier)
        self.assertEqual(min(x.amount for x in p.prices if x.amount > 0), 12.0)
        self.assertTrue(p.social_proof)
        self.assertTrue(any("agenc" in a for a in p.audiences))
        self.assertIn("zapier", p.integrations)

    def test_code_blocks_ignored(self):
        md = "# Title\n\n```\n# not a heading $999\n```\n\nReal paragraph with enough words here."
        p = profile_markdown(md)
        self.assertEqual(p.headings, ["Title"])
        self.assertEqual(p.prices, [])

    def test_external_links(self):
        md = "# T\n\n[a](https://x.example/a) [b](https://other.example/b) [c](/local)"
        p = profile_markdown(md, url="https://x.example")
        self.assertEqual((p.links_internal, p.links_external), (2, 1))


if __name__ == "__main__":
    unittest.main()
