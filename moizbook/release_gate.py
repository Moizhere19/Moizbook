"""Validate a local Moizbook release manifest; never authorize or publish remotely."""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path, PurePosixPath

CHECKS = ("editorial", "reader_test", "rights", "facts", "ai_disclosure", "format", "platform_policy", "owner_approval")
PLATFORMS = {"gumroad"}
FORMATS = {".pdf", ".epub", ".png", ".jpg", ".jpeg"}
HUMAN = {"editorial", "reader_test", "owner_approval"}
NOTE = "Local evidence consistency only; not proof of approval, payment, or platform acceptance."

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def unique_object(items):
    obj = {}
    for key, value in items:
        if key in obj:
            raise ValueError(f"Duplicate manifest field: {key}")
        obj[key] = value
    return obj

def load_manifest(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)

def safe_file(root, name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,199}", name):
        raise ValueError("invalid artifact name")
    p = PurePosixPath(name)
    if p.as_posix() != name or any(part in {".", ".."} for part in p.parts) or p.suffix.lower() not in FORMATS:
        raise ValueError("unsafe artifact path or unsupported type")
    root = root.resolve()
    target = root
    for part in p.parts:
        target = target / part
        if target.is_symlink():
            raise ValueError("artifact path contains symlink")
    if not target.resolve().is_relative_to(root) or not target.is_file():
        raise ValueError("artifact is not a regular file")
    return target

def file_format_ok(path):
    with path.open("rb") as f:
        head = f.read(16)
        if path.suffix.lower() == ".pdf":
            f.seek(max(0, path.stat().st_size - 4096))
            return head.startswith(b"%PDF-") and b"%%EOF" in f.read()
    if path.suffix.lower() == ".epub":
        try:
            with zipfile.ZipFile(path) as z:
                i = z.getinfo("mimetype")
                return (i.file_size == 20 and i.compress_type == zipfile.ZIP_STORED
                        and z.infolist()[0].filename == "mimetype"
                        and z.read(i) == b"application/epub+zip"
                        and "META-INF/container.xml" in z.namelist())
        except (KeyError, zipfile.BadZipFile):
            return False
    return head.startswith(b"\x89PNG\r\n\x1a\n") if path.suffix.lower() == ".png" else head.startswith(b"\xff\xd8\xff")

def filled(value, limit):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit

def valid_listing(v):
    return (isinstance(v, dict) and set(v) == {"title", "description", "currency", "price_cents", "ai_use"}
            and filled(v["title"], 150) and filled(v["description"], 5000)
            and v["currency"] == "USD" and type(v["price_cents"]) is int
            and 100 <= v["price_cents"] <= 1_000_000
            and v["ai_use"] in ("none", "assisted", "generated"))

def validate(record, root):
    if not isinstance(record, dict):
        return ["Manifest must be an object"]
    errors = []
    platform = record.get("platform")
    if not isinstance(platform, str) or platform not in PLATFORMS:
        errors.append("Unsupported or prohibited platform")
    if "amazon_distribution_disabled" in record and record["amazon_distribution_disabled"] is not True:
        errors.append("Amazon distribution is prohibited")
    listing = record.get("listing")
    if not valid_listing(listing):
        errors.append("Missing or invalid exact listing metadata")
    files = record.get("files")
    roles = record.get("roles")
    if not isinstance(files, dict) or not files or len(files) > 3:
        errors.append("Expected one or two book formats and exactly one cover")
        files = {}
    if (not isinstance(roles, dict) or set(roles) != set(files)
            or any(v not in ("book", "cover") for v in roles.values())
            or list(roles.values()).count("cover") != 1 or "book" not in roles.values()):
        errors.append("Each artifact needs a valid role; book and cover required")
        roles = {}
    actual = {}
    for name, expected in files.items():
        try:
            path = safe_file(root, name)
            ext = path.suffix.lower()
            if ((roles.get(name) == "book" and ext not in {".pdf", ".epub"})
                or (roles.get(name) == "cover" and ext in {".pdf", ".epub"})
                or not file_format_ok(path)):
                raise ValueError("file format or role mismatch")
            actual[name] = digest(path)
            if actual[name] != expected:
                errors.append(f"Changed file: {name}")
        except (OSError, ValueError, TypeError):
            errors.append(f"Invalid file: {name}")
    approvals = record.get("approvals")
    if not isinstance(approvals, dict):
        approvals = {}
    for check in CHECKS:
        a = approvals.get(check)
        if (not isinstance(a, dict) or a.get("status") != "approved"
            or not filled(a.get("reviewer"), 200) or not filled(a.get("evidence"), 3000)
            or a.get("files") != actual or a.get("platform") != platform
            or a.get("listing") != listing or a.get("roles") != roles):
            errors.append(f"Missing or stale approval: {check}")
        elif check in HUMAN and a.get("human_review") is not True:
            errors.append(f"Human review required: {check}")
    return errors

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    args = p.parse_args()
    try:
        record = load_manifest(args.manifest)
        errors = validate(record, args.manifest.resolve().parent)
    except (OSError, ValueError, TypeError) as exc:
        errors = [str(exc)]
    print(json.dumps({"ready": not errors, "errors": errors, "note": NOTE}, indent=2))
    return int(bool(errors))

if __name__ == "__main__":
    raise SystemExit(main())
