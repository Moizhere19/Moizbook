---
name: moizbook
description: Research, edit, and prepare rights-cleared ebooks for an owner-reviewed Gumroad handoff, or inspect normalized sales and costs. No Amazon and no unattended merchant actions.
---

# Moizbook V1

Use this skill for one title at a time. The original Beyondwords installation remains a separate upstream reference, not a Moizbook integration. Do not invoke its account, browser, ads, auto-monitor or distribution routes. Moizbook does not support Amazon, alias accounts, payouts, ads, spending, outreach or any indirect distribution to Amazon.

1. Research a specific reader problem. Record dated firsthand evidence and competing offers with links, one reason the idea may not work, and a small demand test. Rankings, asking prices and AI text are not proof of sales.
2. Write a brief: reader, outcome, boundaries, outline, voice, source plan and rights inventory. Write chapters from original notes, track sources and assistance by asset, and run `python -m moizbook.editorial brief.json manuscript.md` before human line editing, fact review and fresh-reader testing. A similarity flag is a review prompt, never an originality verdict. Do not reproduce paid competitor content or fabricate quotes, rights, reviews or compliance evidence.
3. Produce PDF or EPUB and a cover in a private workspace. For simple text use `python -m moizbook.export_epub manuscript.md draft.epub --author "Author"`. Open final files in independent viewers and verify layout, links, toc, metadata and accessibility; format signatures alone are not adequate. Register exact title, price and AI usage and take local SHA-256 hashes with `python -m moizbook.manifest_seed --help`. Any revision restarts affected reviews.
4. From the source root or installed skill's `runtime` directory, run `python -m moizbook.release_gate /private/book/manifest.json`. An evidence pass is not authentication, authorization, or venue acceptance. For a pass, run `python -m moizbook.gumroad_packet /private/book/manifest.json /private/book/new-handoff.zip`. Upload only the book from the buyer-files folder, never the entire handoff or reviews. Catalog writes are not automated: real draft creation and publication require separate explicit authorization. Do not use public hosting for private buyer assets.
5. Record realized sales/fees/refunds and separate costs using `python -m moizbook.sales_ledger` with normalized reports, not a projected royalty. Do not retain buyer names, contact details or banking records. Keep sales and payout totals separate and currencies separate.

The Gumroad workflow is local-only by default. Other storefronts are evaluations, not enabled platforms. Stop before any state-changing service action beyond this local handoff.
