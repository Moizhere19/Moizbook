import contextlib
from datetime import date
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

try:
    from .editorial import main, manuscript_findings, research_findings
except ImportError:
    from editorial import main, manuscript_findings, research_findings


AS_OF = date(2026, 12, 9)
A = """At the edge of the fictional harbour a baker counts baskets before dawn. Each crate takes a numbered tag; the helper checks the tags before taking the next crate. The lantern by the loading door stays lit until the last basket has left."""
B = """Inside the small observatory a visitor can write down the clouds they see from the yard. The keeper draws them onto a sheet of blue paper and compares the sketches with an older notebook after lunch, without trying to predict a storm."""
MANUSCRIPT = f"# A fictional field guide\n\n## Harbour\n\n{A}\n\n## Observatory\n\n{B}\n"


def brief():
    return {
        "buyer": "An apprentice preparing for a fictional dock shift",
        "pain": "Loses their place while sorting reusable shipping baskets.",
        "alternatives": [
            {"name": "Manual checklist", "tradeoff":"Cheap but requires notes every shift.", "source_id":"interview1"},
            {"name": "Tag kit", "tradeoff":"Reusable but must be stored securely.", "source_id":"listing1"},
        ],
        "differentiator": "An example with printable reminders for a low-tech shared work area.",
        "validation_plan": "Ask two volunteers to explain how they would use one fictional example and take notes.",
        "sources": [
            {"id":"interview1","type":"buyer_interview","observed_on":"2026-12-08","private_ref":"fixture-A","finding":"Volunteer described a simple written shift checklist."},
            {"id":"listing1","type":"marketplace_listing","observed_on":"2026-12-09","url":"https://catalog.example.com/tags","finding":"The fictional reusable kit is listed, with unknown sales."},
        ],
        "sales_claims": [],
    }


def transaction():
    return {"source_id":"sales1","metric":"units","value":3,"scope":"fictional tag-kit test",
            "period_start":"2026-12-07","period_end":"2026-12-08"}


class ResearchTests(unittest.TestCase):
    def test_good_brief(self):
        self.assertEqual(research_findings(brief(), AS_OF), ([], []))

    def test_listing_is_not_sales_evidence(self):
        r = brief()
        claim = transaction()
        claim["source_id"] = "listing1"
        r["sales_claims"] = [claim]
        r["sources"][1]["measurements"] = [dict(claim)]
        self.assertIn("listings/rank/price", " ".join(research_findings(r, AS_OF)[0]))

    def test_claim_matches_actual_record_and_timing(self):
        r = brief()
        claim = transaction()
        r["sales_claims"] = [claim]
        r["sources"].append({"id":"sales1","type":"seller_analytics","observed_on":"2026-12-08",
                             "private_ref":"fixture-sales","finding":"Fictional seller analytics verifies three paid units.",
                             "measurements":[dict(claim)]})
        self.assertEqual(research_findings(r, AS_OF), ([], []))
        claim["value"] = 300
        self.assertTrue(research_findings(r, AS_OF)[0])
        claim["value"] = 3
        r["sources"][-1]["observed_on"] = "2026-12-07"
        self.assertTrue(research_findings(r, AS_OF)[0])

    def test_future_date_duplicate_id_and_unknown_alternative(self):
        r = brief()
        r["sources"][1]["observed_on"] = "2026-12-10"
        r["sources"].append(dict(r["sources"][0]))
        errors, _ = research_findings(r, AS_OF)
        for expected in ("future", "duplicate ID", "Alternative 2"):
            self.assertIn(expected, " ".join(errors))

    def test_no_buyer_evidence_warns(self):
        r = brief()
        r["sources"][0].update(type="first_party_docs", url="https://docs.example.com/list")
        errors, warnings = research_findings(r, AS_OF)
        self.assertEqual(errors, [])
        self.assertIn("not demand", warnings[0])

    def test_same_host_not_independent(self):
        r = brief()
        r["sources"][0].update(type="first_party_docs", url="https://catalog.example.com/list")
        self.assertIn("two independently", " ".join(research_findings(r, AS_OF)[0]))

    def test_bad_input_does_not_crash(self):
        r = brief()
        r["alternatives"].append({"name": "Broken", "source_id": ["listing1"], "tradeoff":"This should be rejected."})
        r["sources"][0]["type"] = {}
        self.assertGreaterEqual(len(research_findings(r, AS_OF)[0]), 2)


class ManuscriptTests(unittest.TestCase):
    def test_clean_sections(self):
        self.assertEqual(manuscript_findings(MANUSCRIPT), ([], [], []))

    def test_markers_heading_length_and_fence(self):
        errors, _, _ = manuscript_findings("# Title\n\n## TODO\n\n[insert citation]\n\n```python\npass")
        for expected in ("at least two", "35 prose", "Unclosed", "editorial marker"):
            self.assertIn(expected, " ".join(errors))

    def test_fenced_content_is_not_counted_as_prose(self):
        self.assertEqual(manuscript_findings(MANUSCRIPT.replace(A, A + "\n\n```python\n# TODO\n```"))[0], [])

    def test_internal_repetition_normalized(self):
        errors, warnings, matches = manuscript_findings(MANUSCRIPT.replace(B, A.upper()))
        self.assertEqual(errors, [])
        self.assertTrue(warnings)
        self.assertEqual([(x["kind"], x["comparison"]) for x in matches], [("exact", "manuscript")])

    def test_near_match_to_external_comparison_only(self):
        contrast = A.replace("baker", "clerk").replace("numbered", "yellow")
        errors, warnings, matches = manuscript_findings(MANUSCRIPT, [("corpus_1", contrast)])
        self.assertEqual(errors, [])
        self.assertTrue(warnings)
        self.assertEqual([(x["kind"], x["comparison"]) for x in matches], [("near", "corpus_1")])
        self.assertEqual(matches[0]["other_line"], 1)

    def test_emits_report_exit_codes_and_does_not_echo_corpus(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r, m, c = [root / f for f in ("r.json", "m.md", "other.md")]
            r.write_text(json.dumps(brief()))
            m.write_text(MANUSCRIPT)
            c.write_text(A)
            cases = [(0, []), (2, ["--corpus", str(c)]), (1, ["--as-of", "invalid"])]
            for code, extra in cases:
                with self.subTest(code=code), contextlib.redirect_stdout(StringIO()) as output:
                    self.assertEqual(main([str(r), str(m), "--as-of", AS_OF.isoformat(), *extra]), code)
                    result = json.loads(output.getvalue())
                    self.assertIn("human_review", result)
                    self.assertNotIn("edge of the fictional harbour", output.getvalue())
