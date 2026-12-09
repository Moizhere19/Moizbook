# Sales and profitability, V1

The ledger reads local normalized files, calculates integer cents, and prints JSON. It never reads a store account, sends requests, imports payment details, publishes listings or spends money. Pass de-identified inputs only. Do not point it at a raw sales export or load customer-level reporting into a public repository. No direct platform import is implemented here.

From this repository or installed skill directory:

    python moizbook/sales_ledger.py sales.csv costs.json --from-date 2026-12-01 --to-date 2026-12-31

## Input

Provide a UTF-8 CSV with the exact header below, or a JSON array of objects with the same fields. Include only a stable opaque event ID, platform, internal catalog ID, the chosen accounting date, currency, event kind and positive amount (zero is allowed). No names, emails, addresses, order notes, payment instruments, tax identifiers, or buyer-level analytics. Currency must be one of the supported two-decimal currency codes listed in the code; no exchange rates or cross-currency totals.

A fictional example (save as sales.csv):

    platform,event_id,book_id,date,currency,kind,amount_cents
    gumroad,sale-001,book-demo,2026-12-09,USD,sale,1000
    gumroad,sale-001-fee,book-demo,2026-12-09,USD,fee,150
    gumroad,refund-001,book-demo,2026-12-09,USD,refund,200
    gumroad,refund-001-fee-credit,book-demo,2026-12-09,USD,fee_credit,30
    gumroad,expense-001,book-demo,2026-12-09,USD,cost,275
    gumroad,expense-credit-001,book-demo,2026-12-09,USD,cost_credit,25

Use amount before fees and refunds for a sale; exclude taxes collected by the marketplace for authorities. Map from a verified reporting breakdown; never use a payout or already-net total as gross and then subtract the same amounts again. Use a positive refund for refunded gross, fee for fees borne by the seller, fee_credit for a fee reversed, cost for other costs you actually include (such as editing or ad costs), and cost_credit for their reversal. Use consistent dates and currency. Do not multiply one shared cost across multiple channels: assign it once to an appropriate project or treat as a separately tracked cost outside this report. Do not record real or test sales as each other. The ledger intentionally does not guess how merchant-report columns map to these fields.

One source transaction can produce multiple events with different stable IDs. Stable platform + event ID de-duplicates exact repeated rows across files; contradictory rows fail the whole report rather than silently overwrite. IDs are case-sensitive other than platform. Date filters are inclusive and apply to the event date: post-period refunds do not rewrite the sale period and refund-only periods can be negative. All supplied records, including outside the selected period, are validated and participate in duplicate detection.

## Interpreting the example

USD 10.00 gross − 2.00 refunds − (1.50 fees − 0.30 fee credit) = USD 6.80 after fees/refunds. Subtract logged costs of 2.75 − 0.25 = USD 4.30 contribution. This is not a bank payout, exchange rate, tax figure or guaranteed profit. It excludes anything you did not record. To reconcile a platform statement, compare the same book/currency/period and account for settlement timing and any report-level adjustments separately.

Run regressions with:

    PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s moizbook -p test_sales_ledger.py -v
