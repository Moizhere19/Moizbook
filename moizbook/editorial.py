"""Local research and manuscript lint; findings are triage, not release approval."""
from argparse import ArgumentParser
from datetime import date
from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit

SOURCE_TYPES = {"first_party_docs", "marketplace_listing", "buyer_interview",
                "customer_review", "seller_analytics", "audited_sales_report"}
PRIVATE_TYPES = {"buyer_interview", "seller_analytics"}
SALES_TYPES = {"seller_analytics", "audited_sales_report"}
REVIEW_LIMITS = (
    "Manually verify each source, excerpt, number and material factual claim.",
    "Check rights, permissions, attribution and title/cover similarity with humans.",
    "Record the actual use of AI and verify destination-specific disclosure rules.",
    "Review similarity passages in context; neither a flag nor a clean report proves plagiarism or originality.",
    "Human editorial and reader reviews, format validation and owner authorization remain separate.",
)
TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
PLACEHOLDER = re.compile(
    r"\b(?:TODO|TBD|FIXME|Lorem ipsum)\b|\[(?:insert|placeholder|citation needed)\b[^\]\n]*\]"
    r"|\{\{[^}\n]{1,80}\}\}", re.IGNORECASE)
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
MAX_ARTIFACT = 1_000_000
MAX_PASSAGES = 400


def filled(value, minimum=1):
    return isinstance(value, str) and len(value.strip()) >= minimum


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", value) is not None


def iso_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Expected YYYY-MM-DD")
    return date.fromisoformat(value)


def public_source(value):
    if not filled(value):
        return False
    try:
        u = urlsplit(value)
        return u.scheme == "https" and bool(u.hostname and "." in u.hostname) and not u.username and not u.password
    except ValueError:
        return False


def research_findings(record, as_of):
    """Return failures and cautions; source kinds and IDs are reviewer assertions."""
    errors, warnings = [], []
    if not isinstance(record, dict):
        return ["Research brief must be a JSON object."], warnings
    if not filled(record.get("buyer"), 10):
        errors.append("Identify a specific intended buyer.")
    if not filled(record.get("pain"), 20):
        errors.append("Describe a concrete buyer problem.")
    alts = record.get("alternatives")
    if not isinstance(alts, list) or len({x.get("name", "").strip().casefold()
           for x in alts if isinstance(x, dict) and filled(x.get("name"))}) < 2:
        errors.append("Record at least two distinct alternatives, including a manual workaround if relevant.")
    if not filled(record.get("differentiator"), 20):
        errors.append("Explain a concrete difference from existing alternatives.")
    if not filled(record.get("validation_plan"), 20):
        errors.append("Specify how demand will be tested without treating an estimate as a sale.")
    sources = record.get("sources")
    if not isinstance(sources, list):
        return errors + ["Provide a dated evidence list."], warnings
    index = {}
    origins = set()
    for i, src in enumerate(sources, 1):
        if not isinstance(src, dict) or not identifier(src.get("id")):
            errors.append(f"Source {i}: provide a short unique ID.")
            continue
        key = src["id"]
        if key in index:
            errors.append(f"Source {i}: duplicate ID {key}.")
            continue
        index[key] = None
        kind = src.get("type")
        if not isinstance(kind, str) or kind not in SOURCE_TYPES or not filled(src.get("finding"), 15):
            errors.append(f"Source {key}: invalid evidence type or missing concrete finding.")
            continue
        try:
            stamp = iso_date(src.get("observed_on"))
            if stamp > as_of:
                raise ValueError("Future observation")
        except ValueError:
            errors.append(f"Source {key}: invalid or future observation date.")
            continue
        link = src.get("url")
        ref = src.get("private_ref")
        if public_source(link):
            origin = ("public", urlsplit(link).hostname.lower())
        elif kind in PRIVATE_TYPES and identifier(ref):
            origin = ("private", ref.lower())
        else:
            errors.append(f"Source {key}: include an HTTPS source or an anonymized private evidence reference.")
            continue
        origins.add(origin)
        if (as_of - stamp).days > 365:
            warnings.append(f"Source {key}: observation is over one year old; recheck relevance.")
        index[key] = src
    if len(origins) < 2:
        errors.append("Need two independently identifiable source origins; repeated links to one host do not count.")
    if not any(src and src["type"] in {"buyer_interview", "customer_review", *SALES_TYPES}
               for src in index.values()):
        warnings.append("No direct buyer or transaction evidence; supply listings are not demand validation.")
    if isinstance(alts, list):
        for i, alt in enumerate(alts, 1):
            if (not isinstance(alt, dict) or not filled(alt.get("name"))
                or not filled(alt.get("tradeoff"), 10)
                or not identifier(alt.get("source_id")) or not index.get(alt["source_id"])):
                errors.append(f"Alternative {i}: name, tradeoff and valid source ID required.")
    claims = record.get("sales_claims", [])
    if not isinstance(claims, list):
        errors.append("Sales claims must be an array; use [] if sales are unknown.")
        claims = []
    for i, claim in enumerate(claims, 1):
        if not isinstance(claim, dict) or not identifier(claim.get("source_id")):
            errors.append(f"Sales claim {i}: quantified sales require an identified transaction source.")
            continue
        src = index.get(claim["source_id"])
        try:
            start, end = iso_date(claim.get("period_start")), iso_date(claim.get("period_end"))
            if not (start <= end <= as_of):
                raise ValueError("Invalid period")
        except ValueError:
            errors.append(f"Sales claim {i}: invalid reporting period.")
            continue
        metric, value = claim.get("metric"), claim.get("value")
        fields = ("scope", "period_start", "period_end", "metric", "value")
        if metric == "revenue_minor":
            fields += ("currency",)
        measurements = src.get("measurements", []) if src else []
        recorded = isinstance(measurements, list) and any(
            isinstance(measurement, dict)
            and type(measurement.get("value")) is int
            and all(measurement.get(k) == claim.get(k) for k in fields)
            for measurement in measurements
        )
        if (not src or src["type"] not in SALES_TYPES or not filled(claim.get("scope"), 8)
            or metric not in ("units", "revenue_minor") or type(value) is not int or value < 0
            or (metric == "revenue_minor" and (not isinstance(claim.get("currency"), str)
                    or not re.fullmatch(r"[A-Z]{3}", claim["currency"])))
            or iso_date(src["observed_on"]) < end or not recorded):
            errors.append(f"Sales claim {i}: match scope, period, metric and value to recorded sales evidence; listings/rank/price are not sales.")
    return errors, warnings


def words(text):
    return TOKEN.findall(unicodedata.normalize("NFKC", text).casefold())


def parse_manuscript(text):
    headings, passages = [], []
    pending = []
    fenced = None
    def flush():
        if pending:
            value = " ".join(pending)
            passages.append((value, line_start[0]))
            pending.clear()
    line_start = [0]
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        fence = re.match(r"^(`{3,}|~{3,})(.*)$", line)
        if fenced:
            if fence and not fence[2].strip() and fence[1][0] == fenced[0] and len(fence[1]) >= len(fenced):
                fenced = None
            continue
        if fence:
            flush()
            fenced = fence[1]
            continue
        h = HEADING.fullmatch(line)
        if h and h[2].strip():
            flush()
            headings.append((len(h[1]), h[2].strip(), number))
        elif not line:
            flush()
        else:
            if not pending:
                line_start[0] = number
            pending.append(line)
    flush()
    return headings, passages, bool(fenced)


def manuscript_findings(text, corpus=()):
    errors, warnings, similarities = [], [], []
    headings, raw, open_fence = parse_manuscript(text)
    if sum(level == 1 for level, _, _ in headings) != 1 or not headings or headings[0][0] != 1:
        errors.append("Use exactly one H1 title before chapter headings.")
    chapters = [line for level, _, line in headings if level == 2]
    if len(chapters) < 2:
        errors.append("Provide at least two H2 chapters or sections.")
    for left, right in zip(chapters, chapters[1:] + [float("inf")]):
        if sum(len(words(s)) for s, n in raw if left < n < right) < 35:
            errors.append(f"Section on line {left} has fewer than 35 prose tokens; review the draft.")
    seen = set()
    for level, title, n in headings:
        key = level, tuple(words(title))
        if key in seen:
            warnings.append(f"Line {n}: repeated heading.")
        seen.add(key)
    if open_fence:
        errors.append("Unclosed Markdown code fence.")
    for body, n in raw + [(title, n) for _, title, n in headings]:
        if PLACEHOLDER.search(body):
            errors.append(f"Line {n}: unresolved editorial marker in this passage.")
    def passages(source):
        return [(w, n) for s, n in source if len(w := tuple(words(s))) >= 15]
    current = passages(raw)
    refs = [(key, w, n) for key, body in corpus for w, n in passages(parse_manuscript(body)[1])]
    if len(current) + len(refs) > MAX_PASSAGES:
        errors.append(f"Comparison exceeds {MAX_PASSAGES} eligible passages; split editorial checks by section.")
        return errors, warnings, similarities
    if any(len(w) > 4000 for w, _ in current) or any(len(w) > 4000 for _, w, _ in refs):
        errors.append("A prose passage exceeds 4,000 tokens; break large passages into paragraphs.")
        return errors, warnings, similarities
    @lru_cache(maxsize=MAX_PASSAGES)
    def shingles(tokens):
        return set(zip(tokens, tokens[1:], tokens[2:]))
    def compare(a, b):
        if a == b:
            return 1.0
        sa, sb = shingles(a), shingles(b)
        if min(len(sa), len(sb)) < 10 or min(len(sa),len(sb))/max(len(sa),len(sb)) < .70:
            return 0.0
        return len(sa & sb) / len(sa | sb)
    for i, (w, n) in enumerate(current):
        for key, other, other_n in refs + [("manuscript", p, pn) for p, pn in current[:i]]:
            score = compare(w, other)
            if score >= .70:
                similarities.append({"line": n, "comparison": key, "other_line": other_n,
                                     "kind": "exact" if w == other else "near",
                                     "score": round(score, 3)})
                if len(similarities) == 100:
                    warnings.append("Similarity report stopped after 100 signals.")
                    return errors, warnings, similarities
    if similarities:
        warnings.append("Review flagged repeated or similar passages before continuing.")
    return errors, warnings, similarities


def read_text(path):
    with path.open("rb") as f:
        raw = f.read(MAX_ARTIFACT + 1)
    if len(raw) > MAX_ARTIFACT:
        raise ValueError("Artifact exceeds 1 MB; review smaller sections.")
    return raw.decode("utf-8-sig")


def main(argv=None):
    p = ArgumentParser(description=__doc__)
    p.add_argument("research", type=Path)
    p.add_argument("manuscript", type=Path)
    p.add_argument("--corpus", action="append", type=Path, default=[])
    p.add_argument("--as-of", default=str(date.today()))
    ns = p.parse_args(argv)
    report = {"errors": [], "warnings": [], "similarities": [], "human_review": REVIEW_LIMITS}
    try:
        if len(ns.corpus) > 5:
            raise ValueError("Use at most five authorized local corpus files per run.")
        r_error, r_warn = research_findings(json.loads(read_text(ns.research)), iso_date(ns.as_of))
        corpus = [(f"corpus_{i}", read_text(path)) for i, path in enumerate(ns.corpus, 1)]
        m_error, m_warn, signals = manuscript_findings(read_text(ns.manuscript), corpus)
        report.update(errors=r_error + m_error, warnings=r_warn + m_warn, similarities=signals)
    except (OSError, ValueError) as e:
        report["errors"] = [str(e)]
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if report["errors"] else 2 if report["warnings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
