"""Fail-closed release evidence gate for Moizbook; no network or publishing actions."""
import argparse
import hashlib
import json
from pathlib import Path

CHECKS = ("editorial", "reader_test", "rights", "facts", "ai_disclosure", "format", "platform_policy", "owner_approval")
PLATFORMS = {"gumroad", "kobo", "apple_books", "google_play_books", "lulu", "draft2digital"}

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def validate(record, root):
    errors = []
    if not isinstance(record, dict):
        return ["Manifest must be an object"]
    platform = record.get("platform")
    if platform not in PLATFORMS:
        errors.append("Unsupported or prohibited platform")
    if platform in {"lulu", "draft2digital"} and record.get("amazon_distribution_disabled") is not True:
        errors.append("Amazon distribution must be explicitly disabled")
    files = record.get("files")
    actual = {}
    if not isinstance(files, dict) or not files:
        errors.append("No release files")
    else:
        for name, expected in files.items():
            try:
                p = (root / name).resolve()
                if not p.is_relative_to(root.resolve()) or not p.is_file():
                    raise ValueError("not a safe regular file")
                actual[name] = digest(p)
                if actual[name] != expected:
                    errors.append(f"Changed file: {name}")
            except (OSError, ValueError, TypeError):
                errors.append(f"Invalid file: {name}")
    approvals = record.get("approvals", {})
    if not isinstance(approvals, dict):
        approvals = {}
    for check in CHECKS:
        a = approvals.get(check)
        if not isinstance(a, dict) or a.get("status") != "approved" or not isinstance(a.get("reviewer"), str) or not a["reviewer"].strip() or not isinstance(a.get("evidence"), str) or not a["evidence"].strip() or a.get("files") != actual or a.get("platform") != platform:
            errors.append(f"Missing or stale approval: {check}")
        elif check in {"editorial", "reader_test"} and a.get("human_review") is not True:
            errors.append(f"Human review required: {check}")
    return errors

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    args = p.parse_args()
    try:
        record = json.loads(args.manifest.read_text(encoding="utf-8"))
        errors = validate(record, args.manifest.resolve().parent)
    except (OSError, ValueError, TypeError) as exc:
        errors = [str(exc)]
    print(json.dumps({"ready": not errors, "errors": errors, "note": "Evidence record check only; no proof of review authenticity or platform acceptance."}, indent=2))
    return int(bool(errors))

if __name__ == "__main__":
    raise SystemExit(main())
