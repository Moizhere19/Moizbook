import contextlib
import csv
from datetime import date
import io
import json
from pathlib import Path
import tempfile
import unittest

from sales_ledger import FIELDS, load_events, main, normalize, summarize


def row(event_id="e1", kind="sale", amount_cents=1000, **kwargs):
    return {
        "platform": "gumroad", "event_id": event_id, "book_id": "book-demo",
        "date": "2026-12-09", "currency": "USD", "kind": kind,
        "amount_cents": amount_cents, **kwargs,
    }


class SalesLedgerTests(unittest.TestCase):
    def report(self, rows, **kwargs):
        return summarize(map(normalize, rows), **kwargs)

    def test_refunds_fees_costs_and_credits(self):
        report = self.report([
            row(), row("e2", "refund", 200), row("e3", "fee", 150), row("e4", "fee_credit", 30),
            row("e5", "cost", 275), row("e6", "cost_credit", 25),
        ])
        self.assertEqual(report["by_currency"]["USD"], {
            "gross_sales_cents": 1000, "refunds_cents": 200, "fees_net_cents": 120,
            "net_sales_after_refunds_and_fees_cents": 680, "logged_costs_net_cents": 250,
            "contribution_after_logged_costs_cents": 430,
        })
        self.assertEqual(report["unique_records_in_period"], 6)

    def test_duplicates_match_after_normalization(self):
        r = self.report([row(), row(platform="GUMROAD ", currency="usd", amount_cents="1000")])
        self.assertEqual(r["duplicate_records_skipped"], 1)
        self.assertEqual(r["by_currency"]["USD"]["gross_sales_cents"], 1000)

    def test_conflict_before_period_filter(self):
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.report([row(), row(amount_cents=999)], start=date(2026, 12, 10))

    def test_currency_platform_and_book_isolation(self):
        r = self.report([row(), row("e2", currency="PKR", amount_cents=575),
                         row(platform="another", book_id="book-b", amount_cents=1200)])
        self.assertEqual(r["by_currency"]["PKR"]["gross_sales_cents"], 575)
        self.assertEqual(r["by_currency"]["USD"]["gross_sales_cents"], 2200)
        self.assertEqual(len(r["by_book_platform"]), 3)
        self.assertNotIn("total_profit", r)

    def test_refund_only_period_can_go_negative(self):
        r = self.report([row(date="2026-11-28"), row("e2", "refund", 1000)],
                        start=date(2026, 12, 9), end=date(2026, 12, 9))
        self.assertEqual(r["by_currency"]["USD"]["contribution_after_logged_costs_cents"], -1000)

    def test_empty_and_reversed_periods(self):
        self.assertEqual(self.report([])["by_currency"], {})
        with self.assertRaisesRegex(ValueError, "from date"):
            self.report([], start=date(2026, 12, 9), end=date(2026, 12, 8))

    def test_amount_currency_date_kind_and_pii_inputs_rejected(self):
        for field, values in {
            "amount_cents": [-1, False, 12.5, "1.00", "1e2", "١٢", 10**13],
            "currency": ["JPY", "ZZZ"], "date": ["2026-02-30", "20261209", "2026-W49-3"],
            "kind": ["payout"], "event_id": ["buyer@example.invalid", "x/y"],
        }.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    normalize(row() | {field: value})
        with self.assertRaisesRegex(ValueError, "remove buyer columns"):
            normalize(row(email="buyer@example.invalid"))

    def test_load_bom_csv_json_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, json_path = (Path(tmp) / n for n in ("sales.csv", "sales.json"))
            with csv_path.open("w", newline="", encoding="utf-8-sig") as file:
                writer = csv.DictWriter(file, FIELDS)
                writer.writeheader()
                writer.writerow(row())
            json_path.write_text(json.dumps([row(), row("e2", "fee", 100)]), encoding="utf-8")
            self.assertEqual(len(list(load_events(csv_path))), 1)
            captured = io.StringIO()
            with contextlib.redirect_stdout(captured):
                self.assertEqual(main([str(csv_path), str(json_path), "--to-date", "2026-12-09"]), 0)
            payload = json.loads(captured.getvalue())
            self.assertEqual(payload["duplicate_records_skipped"], 1)
            self.assertNotIn("event_id", captured.getvalue())
            self.assertEqual(payload["by_currency"]["USD"]["contribution_after_logged_costs_cents"], 900)

    def test_cli_fails_closed_without_leaking_buyer_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sales.csv"
            p.write_text(",".join(FIELDS) + ",email\n" + "gumroad,e1,b,2026-12-09,USD,sale,1000,buyer@example.invalid\n")
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                self.assertEqual(main([str(p)]), 2)
            self.assertEqual(stdout.getvalue(), "")
            self.assertNotIn("buyer@example.invalid", stderr.getvalue())

    def test_malformed_and_duplicate_key_json_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sales.json"
            p.write_text('[{"event_id":"a","event_id":"b"}]')
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                list(load_events(p))
            p.write_text('{}')
            with self.assertRaisesRegex(ValueError, "must be an array"):
                list(load_events(p))


if __name__ == "__main__":
    unittest.main()
