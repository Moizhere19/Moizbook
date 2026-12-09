"""Read-only Moizbook reporting from normalized, de-identified CSV or JSON."""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import date
import json
from pathlib import Path
import re
import sys
from typing import Iterable

FIELDS = ("platform", "event_id", "book_id", "date", "currency", "kind", "amount_cents")
KINDS = ("sale", "refund", "fee", "fee_credit", "cost", "cost_credit")
# V1 only accepts the two-decimal currencies below. No conversions are performed.
CURRENCIES = frozenset(
    "USD PKR EUR GBP CAD AUD NZD INR CHF SEK NOK DKK PLN ZAR BRL MXN HKD SGD AED SAR CNY".split()
)
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}", re.ASCII)
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)
CENTS = re.compile(r"[0-9]{1,13}", re.ASCII)
MAX_AMOUNT = 9_999_999_999_999


@dataclass(frozen=True)
class Event:
    platform: str
    event_id: str
    book_id: str
    date: date
    currency: str
    kind: str
    amount_cents: int


def parse_date(value: object) -> date:
    if not isinstance(value, str) or not ISO_DATE.fullmatch(value):
        raise ValueError("date must be YYYY-MM-DD")
    return date.fromisoformat(value)


def token(value: object, label: str) -> str:
    if not isinstance(value, str) or not TOKEN.fullmatch(value.strip()):
        raise ValueError(f"{label} must be an opaque ASCII identifier, not a name or email")
    return value.strip()


def amount(value: object) -> int:
    if isinstance(value, str) and CENTS.fullmatch(value.strip()):
        value = int(value)
    if type(value) is not int or not 0 <= value <= MAX_AMOUNT:
        raise ValueError("amount_cents must be a nonnegative whole number of cents")
    return value


def normalize(row: object) -> Event:
    if not isinstance(row, dict) or set(row) != set(FIELDS):
        raise ValueError("expected exactly the normalized ledger fields; remove buyer columns")
    platform = token(row["platform"], "platform").lower()
    event_id = token(row["event_id"], "event_id")
    book_id = token(row["book_id"], "book_id")
    currency = token(row["currency"], "currency").upper()
    kind = token(row["kind"], "kind").lower()
    if currency not in CURRENCIES:
        raise ValueError("currency not supported in this two-decimal ledger")
    if kind not in KINDS:
        raise ValueError("unknown ledger event kind")
    return Event(platform, event_id, book_id, parse_date(row["date"]), currency, kind, amount(row["amount_cents"]))


def _unique_json_keys(pairs: list[tuple]) -> dict:
    row = {}
    for k, v in pairs:
        if k in row:
            raise ValueError("duplicate JSON key")
        row[k] = v
    return row


def load_events(path: Path) -> Iterable[Event]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        if path.suffix.lower() == ".csv":
            source = csv.DictReader(fh, strict=True)
            if not source.fieldnames or len(source.fieldnames) != len(FIELDS) or set(source.fieldnames) != set(FIELDS):
                raise ValueError("CSV must use exactly the normalized ledger columns")
        elif path.suffix.lower() == ".json":
            source = json.load(fh, object_pairs_hook=_unique_json_keys)
            if not isinstance(source, list):
                raise ValueError("JSON must be an array of normalized ledger events")
        else:
            raise ValueError("expected .csv or .json input")
        for index, row in enumerate(source, 1):
            try:
                yield normalize(row)
            except ValueError as exc:
                raise ValueError(f"record {index}: {exc}") from None


def _sum_fields(totals: dict[str, int]) -> dict[str, int]:
    fees = totals["fee"] - totals["fee_credit"]
    costs = totals["cost"] - totals["cost_credit"]
    net = totals["sale"] - totals["refund"] - fees
    return {
        "gross_sales_cents": totals["sale"], "refunds_cents": totals["refund"],
        "fees_net_cents": fees, "net_sales_after_refunds_and_fees_cents": net,
        "logged_costs_net_cents": costs, "contribution_after_logged_costs_cents": net - costs,
    }


def summarize(events: Iterable[Event], start: date | None = None, end: date | None = None) -> dict:
    if start is not None and end is not None and start > end:
        raise ValueError("from date must not be later than to date")
    seen: dict[tuple[str, str], Event] = {}
    books: dict[tuple[str, str, str], dict[str, int]] = {}
    currencies: dict[str, dict[str, int]] = {}
    duplicate_count = selected_count = 0
    for record, event in enumerate(events, 1):
        key = (event.platform, event.event_id)
        if key in seen:
            if event != seen[key]:
                raise ValueError(f"record {record}: conflicting data for an existing platform event ID")
            duplicate_count += 1
            continue
        seen[key] = event
        if (start is not None and event.date < start) or (end is not None and event.date > end):
            continue
        selected_count += 1
        group = books.setdefault((event.currency, event.platform, event.book_id), dict.fromkeys(KINDS, 0))
        currency = currencies.setdefault(event.currency, dict.fromkeys(KINDS, 0))
        group[event.kind] += event.amount_cents
        currency[event.kind] += event.amount_cents
    return {
        "measure": "contribution after recorded costs; not payout, cash balance, or tax profit",
        "duplicate_records_skipped": duplicate_count,
        "unique_records_in_period": selected_count,
        "by_currency": {currency: _sum_fields(currencies[currency]) for currency in sorted(currencies)},
        "by_book_platform": [
            {"currency": currency, "platform": platform, "book_id": book, **_sum_fields(books[(currency, platform, book)])}
            for currency, platform, book in sorted(books)
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+", help="one or more normalized .csv/.json exports")
    parser.add_argument("--from-date", type=parse_date, help="inclusive event date (YYYY-MM-DD)")
    parser.add_argument("--to-date", type=parse_date, help="inclusive event date (YYYY-MM-DD)")
    args = parser.parse_args(argv)
    try:
        report = summarize((event for path in args.files for event in load_events(path)), args.from_date, args.to_date)
    except OSError:
        print("error: could not open or read input file", file=sys.stderr)
        return 2
    except UnicodeError:
        print("error: input files must use UTF-8", file=sys.stderr)
        return 2
    except csv.Error:
        print("error: malformed CSV", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"error: malformed JSON at line {exc.lineno}, column {exc.colno}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
