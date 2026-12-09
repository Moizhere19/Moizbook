# Moizbook V1 workflow

This independent workflow preserves Beyondwords and its original MIT attribution. The legacy source remains available in the repository for upstream compatibility; its account, ads and publishing routes are not part of Moizbook V1. Never use Amazon, an alias, a replacement account, another person's identity, or a distributor to bypass an Amazon restriction. No charges, outreach, catalog writes or publication are automated.

## First title
- Define a reader problem, alternatives and a reversible demand test. Label asking prices/rankings as supply signals, not unit sales. Store sources, rights evidence, books and review records privately.
- Write from original notes and keep a fact/figure source register. Do separate structural and line edits, check originality signals, validate every puzzle solution where relevant, and request independent human editorial and reader review. Mark AI-generated and AI-assisted material accurately. Never fabricate evidence.
- Produce the digital book and cover. Validate actual exported pages in independent readers; a header check is not PDF/EPUB conformance. The product gate is about a book, not about distributing Moizbook source.
- Register exact listing metadata and artifacts in a JSON manifest. Run the gate, then the local packet builder. A passing gate is required for the packet but is not proof that a reviewer is real, that the owner gave actual merchant consent, or that Gumroad will approve.
- Give the approved seller a private handoff. Reverify platform policy and actual authorization at action time. If separately authorized, create a Gumroad draft with exact approved name/price, upload the private files through the product editor, verify attachment and only publish after separate express approval.

## Gate and packet commands

From repository root or installed runtime (Python 3.10+):

    python -m moizbook.release_gate /private/book/manifest.json
    python -m moizbook.gumroad_packet /private/book/manifest.json /private/book/new-handoff.zip

The manifest is stored next to the private artifacts, not committed. Required fields:
- `platform`: `gumroad` (only active adapter).
- `listing`: exactly `title`, `description`, `currency` (USD), `price_cents` (integer, 100–1000000), and `ai_use` (`none`, `assisted`, `generated`).
- `files`: relative PDF or EPUB filename(s) and an image cover filename mapped to lowercase SHA-256. `roles` matches every key to `book` or `cover`. No symlinks/traversal. The local packet permits 50 MiB per artifact.
- `approvals`: entries for editorial, reader_test, rights, facts, ai_disclosure, format, platform_policy and owner_approval. Each records approved status, reviewer, evidence, and repeats the exact platform, listing, roles and files. For editorial, reader_test and owner_approval include true human_review. Use true records only; a self-asserted JSON field is not authorization. Include date and actual policy source in each platform-policy evidence record; re-review on change or before use.

The output contains `buyer-files/`, `listing-assets/`, `listing.json` and `HANDOFF.txt`, not approval records. The software never uploads that ZIP to Gumroad. Committed regression fixtures are fictional and cannot be reused as real approval.

## Platform evaluation (9 December 2026)
- **Gumroad** first: official [ebook formats](https://gumroad.com/help/article/357-sell-an-ebook), [MCP integration](https://gumroad.com/help/article/355-connect-ai-assistants-to-gumroad), [payouts](https://gumroad.com/help/article/13-getting-paid), [fees](https://gumroad.com/help/article/66-gumroads-fees), [prohibited products](https://gumroad.com/prohibited). Legacy REST [does not create products or upload content](https://gumroad.com/help/article/76-license-keys#faqs). No unauthorized copies. An ebook product is not an AI service; neither assume blanket acceptance nor invent an AI disclosure requirement. Read actual policy for the specific product before handoff.
- **Etsy** conditional/manual: [Pakistan Payoneer eligibility](https://help.etsy.com/hc/en-us/articles/16999319005207-How-Do-I-Use-a-Payoneer-Account-With-Etsy-Payments), [creativity standards](https://www.etsy.com/seller-handbook/article/1275449912004). Don't route AI-generated instructional books there; obey disclosure and eligibility rules.
- **itch.io** conditional/manual for games, comics or creative titles: [AI/quality guidelines](https://itch.io/docs/creators/quality-guidelines), [payouts](https://itch.io/docs/creators/payments). Account and publication eligibility unverified.
- **Kobo** conditional: [rejection guidance](https://kobowritinglife.zendesk.com/hc/en-us/articles/360058975712-Why-was-my-Book-Rejected-or-Blocked); verify eligibility, content and AI restrictions before doing anything.
- **Draft2Digital** and **Google Play Books** deferred: [D2D restrictions](https://draft2digital.com/knowledge-base/#terms-of-service), [Google country list](https://support.google.com/books/partner/table/6052428?hl=en). No fallback may list books on Amazon.

All venue rules can change. This evaluation is not payout, eligibility, legal or revenue assurance.
