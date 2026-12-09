#!/usr/bin/env python3
"""Build/review a deterministic, offline Moizbook portable release."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "moizbook-v1"
MANIFEST = "MOIZBOOK_MANIFEST.json"
SKILL = ".agents/skills/moizbook"
ROOT_FILES = {"LICENSE", "MOIZBOOK.md", "packaging/MOIZBOOK_PORTABLE.md"}
RUNTIME = {"release_gate.py", "gumroad_packet.py", "sales_ledger.py", "editorial.py",
           "export_epub.py", "manifest_seed.py", "test_release_gate.py", "test_sales_ledger.py",
           "test_editorial.py", "test_export_epub.py", "test_installed_journey.py",
           "EDITORIAL.md", "SALES.md", "WORKFLOW.md"}
TOOLS = {"tools/build_moizbook_release.py", "tools/install_moizbook.py", "tools/check_moizbook_release.py"}
SKIP = {"__pycache__", ".pytest_cache", ".git"}
LIMIT = 5_000_000
TOTAL_LIMIT = 20_000_000


def safe_rel(value):
    return (
        isinstance(value, str)
        and bool(value)
        and "\\" not in value and ":" not in value and "\x00" not in value
        and not value.startswith("/")
        and not any(x in ("", ".", "..") for x in value.split("/"))
        and all(re.fullmatch(r"[.a-zA-Z0-9_ -]+", x)
                and not x.endswith((".", " "))
                and not re.fullmatch(r"(?i)(?:con|prn|aux|nul|com[0-9]|lpt[0-9])", x.split(".")[0])
                for x in value.split("/"))
    )


def allowed_rel(value):
    if not safe_rel(value):
        return False
    return value in ROOT_FILES or value in TOOLS or value == f"{SKILL}/SKILL.md" or value in {
        f"moizbook/{entry}" for entry in RUNTIME
    }


def release_sources(root=ROOT):
    fixed = (root / rel for rel in ROOT_FILES | TOOLS)
    paths = set(fixed)
    for rel in ("moizbook", SKILL):
        base = root / rel
        if any(parent.is_symlink() for parent in (base, *base.parents)
               if parent == root or root in parent.parents):
            raise ValueError(f"Symlinked source tree: {rel}")
        for path in base.rglob("*"):
            if set(path.relative_to(base).parts) & SKIP:
                continue
            if path.is_symlink():
                raise ValueError(f"Symlinked source file: {path.relative_to(root)}")
            if path.is_file():
                paths.add(path)
    result = {}
    for path in sorted(paths):
        if any(candidate.is_symlink() for candidate in (path, *path.parents)
               if candidate == root or root in candidate.parents):
            raise ValueError(f"Symlinked source file: {path.relative_to(root)}")
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if not allowed_rel(rel):
            raise ValueError(f"Unexpected file in release source: {rel}")
        if path.stat().st_size > LIMIT:
            raise ValueError(f"Release file too large: {rel}")
        result[rel] = path.read_bytes()
    return result


def require_sources(sources):
    required = {*ROOT_FILES, *TOOLS, f"{SKILL}/SKILL.md", *(f"moizbook/{item}" for item in RUNTIME)}
    missing = sorted(required - sources.keys())
    if missing:
        raise ValueError("Required V1 files absent: " + ", ".join(missing))
    header = sources[f"{SKILL}/SKILL.md"].decode("utf-8").split("---", 2)
    if len(header) < 3 or not re.search(r"(?m)^name:\s*moizbook\s*$", header[1]):
        raise ValueError("Active skill must declare name: moizbook")
    license_bytes = sources["LICENSE"]
    if b"MIT License" not in license_bytes or b"Beyondwords contributors" not in license_bytes:
        raise ValueError("Original MIT attribution missing")


def manifest_for(sources, version):
    return {
        "schema": 1,
        "version": version,
        "files": [{"path": rel, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                  for rel, data in sorted(sources.items())],
    }


def load_manifest(data):
    manifest = json.loads(data)
    if (not isinstance(manifest, dict) or manifest.get("schema") != 1
            or not isinstance(manifest.get("version"), str)
            or not re.fullmatch(r"1\.\d+\.\d+(?:-[a-zA-Z0-9.-]+)?", manifest["version"])
            or not isinstance(manifest.get("files"), list)):
        raise ValueError("Invalid Moizbook release manifest")
    listed = {}
    for ent in manifest["files"]:
        if not isinstance(ent, dict) or not allowed_rel(ent.get("path")):
            raise ValueError("Unexpected path in manifest")
        path = ent["path"]
        if path in listed or type(ent.get("size")) is not int or not 0 <= ent["size"] <= LIMIT or not isinstance(ent.get("sha256"), str) or not re.fullmatch("[0-9a-f]{64}", ent["sha256"]):
            raise ValueError(f"Invalid manifest entry: {path}")
        listed[path] = ent
    if len(listed) != len({path.casefold() for path in listed}):
        raise ValueError("Case-insensitive path collision")
    if sum(x["size"] for x in listed.values()) > TOTAL_LIMIT:
        raise ValueError("Release exceeds portable size limit")
    return manifest, listed


def verify_bytes(path, data, entry):
    if entry["size"] != len(data) or entry["sha256"] != hashlib.sha256(data).hexdigest():
        raise ValueError(f"Release file checksum mismatch: {path}")


def verify_archive(path):
    with zipfile.ZipFile(path) as z:
        members = z.infolist()
        names = [m.filename for m in members]
        if len(names) != len({x.casefold() for x in names}):
            raise ValueError("Duplicate archive member")
        if any(m.is_dir() or not m.filename.startswith(PREFIX + "/") or m.file_size > LIMIT
               or ((m.external_attr >> 16) & 0o170000) == 0o120000 for m in members):
            raise ValueError("Unsafe archive member")
        manifest_name = f"{PREFIX}/{MANIFEST}"
        if manifest_name not in names:
            raise ValueError("Missing archive manifest")
        manifest, listed = load_manifest(z.read(manifest_name))
        if set(names) != {manifest_name, *(f"{PREFIX}/{rel}" for rel in listed)}:
            raise ValueError("Archive contains unlisted files or is missing files")
        sources = {}
        for rel, entry in listed.items():
            info = z.getinfo(f"{PREFIX}/{rel}")
            if info.file_size != entry["size"]:
                raise ValueError(f"Release file size mismatch: {rel}")
            data = z.read(info)
            verify_bytes(rel, data, entry)
            sources[rel] = data
        require_sources(sources)
    return manifest


def build(output, version, root=ROOT):
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Release already exists: {output}")
    sources = release_sources(root)
    require_sources(sources)
    manifest = json.dumps(manifest_for(sources, version), indent=2).encode("utf-8") + b"\n"
    load_manifest(manifest)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Stage, verify, then copy with exclusive creation. No partial file on validation errors.
    with tempfile.TemporaryDirectory(prefix=".moizbook-build-", dir=output.parent) as directory:
        stage = Path(directory) / "release.zip"
        with zipfile.ZipFile(stage, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            for rel, data in sorted({**sources, MANIFEST: manifest}.items()):
                entry = zipfile.ZipInfo(f"{PREFIX}/{rel}", date_time=(1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        result = verify_archive(stage)
        with output.open("xb") as f:
            f.write(stage.read_bytes())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, help="Build a new ZIP at this path")
    parser.add_argument("--verify", type=Path, help="Verify an existing ZIP without extracting")
    parser.add_argument("--version", default="1.0.0")
    args = parser.parse_args()
    if (args.destination is None) == (args.verify is None):
        parser.error("provide exactly one of --destination or --verify")
    try:
        result = verify_archive(args.verify) if args.verify else build(args.destination, args.version)
    except (ValueError, UnicodeError, OSError, zipfile.BadZipFile) as exc:
        parser.exit(2, f"Moizbook release verification failed: {exc}\n")
    print(json.dumps({"version": result["version"], "files_verified": len(result["files"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
