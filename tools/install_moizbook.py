#!/usr/bin/env python3
"""Install the verified portable Moizbook release without network or overwriting."""
import argparse
from pathlib import Path
import tempfile

from build_moizbook_release import (
    MANIFEST, ROOT, SKILL, load_manifest, release_sources, require_sources, verify_bytes,
)


def copy_tree(data, dest):
    for rel, content in data.items():
        path = dest.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(content)


def install(project, root=ROOT):
    if not project.is_dir():
        raise ValueError(f"Project directory does not exist: {project}")
    parent = project / ".agents" / "skills"
    if any(p.is_symlink() for p in (project, parent.parent, parent)):
        raise ValueError("Symlinked installation directory is not supported")
    destination = parent / "moizbook"
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"{destination} already exists; nothing overwritten")
    sources = release_sources(root)
    manifest_path = root / MANIFEST
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise ValueError("Extract a built Moizbook ZIP first; release manifest is missing")
    _, entries = load_manifest(manifest_path.read_bytes())
    if sources.keys() != entries.keys():
        raise ValueError("Extracted release files differ from the manifest")
    for rel, data in sources.items():
        verify_bytes(rel, data, entries[rel])
    require_sources(sources)
    skill = {rel[len(SKILL)+1:]: data for rel, data in sources.items()
             if rel.startswith(f"{SKILL}/")}
    if any(x.split("/")[0].casefold() in {"runtime", "license", MANIFEST.casefold()} for x in skill):
        raise ValueError("Skill contains a reserved installation path")
    runtime = {f"runtime/{rel}": data for rel, data in sources.items()
               if rel.startswith("moizbook/")}
    parent.mkdir(parents=True, exist_ok=True)
    lock = parent / ".moizbook-install.lock"
    with lock.open("x"):
        pass
    try:
        with tempfile.TemporaryDirectory(prefix=".moizbook-stage-", dir=parent) as stage:
            staged = Path(stage) / "skill"
            copy_tree({**skill, **runtime, "LICENSE": sources["LICENSE"],
                       MANIFEST: manifest_path.read_bytes()}, staged)
            if destination.exists() or destination.is_symlink():
                raise FileExistsError(f"{destination} already exists; nothing overwritten")
            staged.rename(destination)
    finally:
        lock.unlink()
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True, help="Existing Codex project folder")
    args = parser.parse_args()
    try:
        destination = install(args.project.absolute())
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Moizbook install failed: {exc}\n")
    print(f"Installed: {destination}")
    print("Open the project in Codex and use $moizbook. Modules are in the skill's runtime folder.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
