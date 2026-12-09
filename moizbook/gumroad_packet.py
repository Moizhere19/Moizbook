"""Create a local Gumroad handoff ZIP. No credentials, HTTP, checkout or publishing."""
import argparse
import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

if __package__:
    from .release_gate import load_manifest, safe_file, validate
else:
    from release_gate import load_manifest, safe_file, validate

MAX_BYTES = 50 * 1024 * 1024

def build_packet(manifest, output):
    manifest, output = Path(manifest).resolve(), Path(output).absolute()
    if output.suffix.lower() != ".zip" or output.exists() or output.is_symlink():
        raise ValueError("Use a new ZIP output path; never overwrite an existing file.")
    record = load_manifest(manifest)
    errors = validate(record, manifest.parent)
    if errors:
        raise ValueError("Release evidence gate failed: " + "; ".join(errors))
    with tempfile.TemporaryFile() as tmp:
        with ZipFile(tmp, "w", ZIP_DEFLATED) as z:
            listing = {"platform": "gumroad", "listing": record["listing"], "files": []}
            for name, expected_hash in sorted(record["files"].items()):
                path = safe_file(manifest.parent, name)
                with path.open("rb") as f:
                    data = f.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    raise ValueError("Artifact exceeds the local 50 MiB handoff limit.")
                if hashlib.sha256(data).hexdigest() != expected_hash:
                    raise ValueError(f"Artifact changed while packaging: {name}")
                folder = "buyer-files" if record["roles"][name] == "book" else "listing-assets"
                dest = f"{folder}/{name}"
                z.writestr(dest, data)
                listing["files"].append({"path": dest, "sha256": expected_hash, "bytes": len(data)})
            z.writestr("listing.json", json.dumps(listing, indent=2, ensure_ascii=False) + "\n")
            z.writestr("HANDOFF.txt", "PRIVATE SELLER HANDOFF\nDo not deliver this complete ZIP to buyers. Upload only the book format(s) under buyer-files in the verified product editor; add the cover from listing-assets separately. Keep approval evidence out of the buyer download. No merchant action has occurred. Draft creation and publishing each require separate current authorization; do not use legacy REST writes or public file hosting.\n")
        tmp.seek(0)
        with output.open("xb") as out:
            shutil.copyfileobj(tmp, out)
    return listing

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    try:
        build_packet(a.manifest, a.output)
    except (OSError, ValueError, BadZipFile) as exc:
        p.exit(1, f"{exc}\n")
    print("Local handoff created; nothing uploaded, created or published on Gumroad.")

if __name__ == "__main__":
    main()
