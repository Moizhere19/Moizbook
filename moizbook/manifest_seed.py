"""Initialize a pending local evidence manifest. Never marks any review approved."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

if __package__:
    from .release_gate import CHECKS, digest, safe_file, file_format_ok, valid_listing
else:
    from release_gate import CHECKS, digest, safe_file, file_format_ok, valid_listing

def seed(destination, books, cover, listing):
    destination = Path(destination)
    if destination.suffix.lower() != ".json" or not valid_listing(listing):
        raise ValueError("A .json output and exact valid listing metadata are required.")
    paths = [*books, cover]
    if len(books) not in (1, 2) or len({str(p).casefold() for p in paths}) != len(paths):
        raise ValueError("Provide one or two distinct book formats and one distinct cover.")
    base = {"platform":"gumroad","listing":listing,"files":{},"roles":{}}
    for name in paths:
        p = safe_file(destination.parent, name)
        role = "cover" if name == cover else "book"
        if (p.suffix.lower() in {".pdf", ".epub"}) != (role=="book") or not file_format_ok(p):
            raise ValueError(f"Artifact type does not match role: {name}")
        base["files"][name], base["roles"][name] = digest(p), role
    record = {**base, "approvals": {
      check: {**deepcopy(base), "status":"pending", "reviewer":"", "evidence":"", "human_review":False}
      for check in CHECKS}}
    with destination.open("x", encoding="utf-8") as f:
        json.dump(record, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return record

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination",type=Path)
    p.add_argument("--book", action="append", required=True, help="Artifact path relative to manifest directory, repeat for a second format")
    p.add_argument("--cover",required=True, help="Path relative to manifest directory")
    p.add_argument("--title",required=True)
    p.add_argument("--description",required=True)
    p.add_argument("--price-cents",type=int,required=True)
    p.add_argument("--ai-use",choices=["none","assisted","generated"],required=True)
    a=p.parse_args()
    try:
        seed(a.destination, a.book, a.cover, {"title":a.title,"description":a.description,
             "price_cents":a.price_cents,"currency":"USD","ai_use":a.ai_use})
    except (OSError,ValueError) as e:
        p.exit(1, f"{e}\n")
    print("Pending manifest created; no approval or seller action recorded.")

if __name__ == "__main__":
    main()
