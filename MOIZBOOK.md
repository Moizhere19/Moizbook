# Moizbook V1

An offline, agent-guided ebook production and Gumroad handoff workflow based on Beyondwords. Use it to research one specific reader problem, revise a manuscript, build a draft, document evidence, and track actual sales and costs. It does not access Amazon, create storefront drafts, publish, pay, advertise, send messages or guarantee approval or sales.

## Install

Requires Python 3.10 or newer. Follow [portable installation](packaging/MOIZBOOK_PORTABLE.md). Open the destination project in Codex and invoke the `moizbook` skill. For offline commands, work from the repository or from `.agents/skills/moizbook/runtime` in the installed project. Keep real books and evidence outside the install/runtime folders and source repository.

## Working sequence

1. Create a [research brief and editorial draft](moizbook/EDITORIAL.md). Run the local preflight; ask a human editor and a test reader to review, and clear facts, rights and AI-use details independently.
2. Export simple text Markdown with one H1 title and H2 chapters:

       python -m moizbook.export_epub manuscript.md draft.epub --author "Your name" --language en

   This small EPUB writer preserves paragraphs, emphasis, subheadings and chapter navigation. It deliberately rejects unsupported layouts rather than promising a faithful export of tables, images, links, lists or code. Design a cover separately. PDF is accepted at the gate if externally prepared. The original Beyondwords PDF/EPUB/Word workflow is preserved in the full repository as legacy, not installed or used for retailer-account actions by Moizbook. Open the generated file in an independent reader and run EPUBCheck before final sign-off; the built-in checks are structural only.
3. Seed the private pending evidence manifest in the same directory as the book and cover:

       python -m moizbook.manifest_seed draft.json --book draft.epub --cover cover.png --title "Your title" --description "Reader benefit and content" --price-cents 900 --ai-use assisted

   Pending is deliberately not ready. Follow the [release checklist and platform evaluation](moizbook/WORKFLOW.md) before building a private Gumroad packet.
4. Use the [sales ledger](moizbook/SALES.md) for normalized files. In a connected host, read authorized Gumroad aggregate totals only when needed for trend comparisons; gross totals do not contain all costs and cannot be treated as profit. No merchant credentials are needed by this package.

## Verification and limitations

Use `python -m unittest discover -s moizbook -v` and `python tools/check_moizbook_release.py`. There is a synthetic CLI integration test which verifies that an unapproved packet is blocked. Fictional approvals in tests are not authorization and must never be used with real content. No live merchant writes or transactions are required to verify this software.

## Attribution

This is a fork of [Beyondwords by BeyondTahir](https://github.com/beyondtahir/beyondwords) and preserves the original MIT notice in [LICENSE](LICENSE). The source checkout retains the original Beyondwords runtime, its credits and nested third-party licenses unchanged. The portable Moizbook runtime contains no legacy fonts, Amazon Ads schema or account/publishing tooling.
