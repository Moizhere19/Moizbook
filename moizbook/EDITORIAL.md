# Moizbook editorial preflight (offline)

Use this before formatting and before requesting a human editorial/reader review.
From the repository, or the installed skill's runtime directory:

    python -m moizbook.editorial research-brief.json manuscript.md --as-of 2026-12-09
    python -m moizbook.editorial research-brief.json manuscript.md --as-of 2026-12-09 --corpus authorized-comparison.md

Pass the actual review date in YYYY-MM-DD form; if omitted, the machine's current date is used. JSON goes to stdout. Exit 0 means no findings from these checks, 1 means missing or invalid inputs or failed checks, and 2 means only warnings for human review. No exit code substitutes for the release gate. No request, model generation, account connection, approval or publication occurs.

## Research brief

Use the following shape with fictional data for a test only. A sound brief names the buyer, describes a specific job or problem, compares at least two practical alternatives, explains one difference the draft could deliver, and states a falsifiable validation plan.

    {
      "buyer": "Fictional night-shift apprentice",
      "pain": "Loses their place while cross-checking a stack of baskets.",
      "alternatives": [
        {"name":"Paper checklist","tradeoff":"Cheap; can be misplaced at handover.","source_id":"interview-1"},
        {"name":"Numbered tag kit","tradeoff":"Reusable; needs a shared storage spot.","source_id":"listing-1"}
      ],
      "differentiator": "A printable, worked handover with limited equipment and no app.",
      "validation_plan": "Ask two test readers to finish the handover and observe mistakes.",
      "sources": [
        {"id":"interview-1","type":"buyer_interview","observed_on":"2026-12-08",
          "private_ref":"anonymized-fixture-1","finding":"The fictional apprentice loses checklist notes between work areas."},
        {"id":"listing-1","type":"marketplace_listing","observed_on":"2026-12-09",
          "url":"https://catalog.example.com/tags","finding":"An example catalogue lists reusable tags. No sales data is visible."}
      ],
      "sales_claims": []
    }

Allowed evidence kinds: first_party_docs, marketplace_listing, buyer_interview, customer_review, seller_analytics, audited_sales_report. Use dates and distinct origins, not two pages of the same hostname. This is a coarse independence check, not independent verification: related domains, duplicate publications and reviewer-supplied IDs can still describe the same source. Every alternative needs a tradeoff and a valid evidence ID. Private evidence references are supported only for anonymized interviews and seller analytics; do not use names, credentials, buyer export rows or personal data. The script does not visit URLs or authenticate their claims. A marketplace listing can show availability, packaging or price; neither listing, review count nor rank establishes units or revenue.

When sales are unknown, leave the sales_claims array empty and say so in prose. For a supported quantified claim, specify source_id, scope, period_start, period_end, metric (units or revenue_minor), and a nonnegative integer value. Include a three-letter currency code for revenue_minor. A seller_analytics or audited_sales_report source must include a measurements array with matching scope, period, metric, value and currency where applicable. Copy values only from authorized aggregate records. Use specific scope, for example "Demo title, paid copies"; report gross vs net separately and never infer profit. The preflight checks declared JSON claims only. A reviewer must look for unsupported sales claims in unstructured brief and manuscript prose too.

## Manuscript

Supply UTF-8 Markdown with one H1 title before two or more H2 sections. The lint reports chapters with fewer than 35 prose tokens, repeated headings, unfinished editorial markers, unclosed fences and repeated/similar passages. Fenced code is excluded from prose lint; manually review its placeholders and correctness. It is not a full Markdown parser or a writing score, and thresholds are just a starting point for a standard short nonfiction manuscript.

With optional same-language local comparison files you are authorized to use, eligible paragraphs (15+ tokens) are compared by normalized exact text or three-token-set Jaccard overlap of at least 0.70. Results contain line locations and score, not copied para­graphs or local file paths; corpus_1 is the first --corpus argument, and so on. Intentional quotes, boilerplate and common phrases can match; rewrites, short copied material or unknown works may not. A clean result is not originality or plagiarism certification. Never upload a private or unauthorized corpus. Input capped at 1 MB per file, five comparison files and 400 eligible paragraphs for combined comparison. For larger works, run sectional comparisons and mark coverage in your review.

## Human editorial handoff

1. Pin the exact research brief, manuscript revision and evidence access details. Validate source quality, date, audience, documented findings and numbers. Mark sales, rankings and estimates separately.
2. Run a human developmental/copy edit, verify facts independently using reputable sources, log any disputed claims and remove unsupported ones. Test with a representative consenting reader.
3. Clear cited excerpts, artwork, titles and other material with a rights reviewer. Record attribution and how AI was actually used. Inspect the current platform's policies and disclosures without bypassing account restrictions. Similarity warnings are an input, not a legal conclusion.
4. Render and visually inspect PDF/EPUB and cover using real format validators as appropriate. Gather truthful evidence, not synthetic approvals, and use Moizbook's separate fail-closed local gate. Owner authorization for a real listing or external action is separate.
