#!/usr/bin/env python3
"""Portable Moizbook package regression checks using an isolated synthetic source."""
import hashlib
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

from build_moizbook_release import PREFIX, ROOT, ROOT_FILES, RUNTIME, SKILL, TOOLS, build, verify_archive
from install_moizbook import install


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.root = self.tmp / "source"
        self.root.mkdir()
        for path in (*(ROOT_FILES - {"LICENSE"}), *(f"moizbook/{item}" for item in RUNTIME),
                     f"{SKILL}/SKILL.md", ".agents/skills/beyondwords/SKILL.md"):
            f = self.root / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("---\nname: moizbook\n---\n" if path == f"{SKILL}/SKILL.md"
                         else "print('portable runtime OK')\n" if path.endswith("release_gate.py")
                         else "fixture\n" if not path.endswith(".py") else "", encoding="utf-8")
        shutil.copyfile(ROOT / "LICENSE", self.root / "LICENSE")
        for path in TOOLS:
            p = self.root / path
            p.parent.mkdir(exist_ok=True)
            shutil.copyfile(ROOT / path, p)
        self.archive = self.tmp / "portable.zip"

    def make(self):
        return build(self.archive, "1.0.0", self.root)

    def extract(self):
        self.make()
        with zipfile.ZipFile(self.archive) as archive:
            archive.extractall(self.tmp / "extracted")
        return self.tmp / "extracted" / PREFIX

    def test_deterministic_and_legacy_skill_excluded(self):
        result = self.make()
        second = self.tmp / "second.zip"
        build(second, "1.0.0", self.root)
        self.assertEqual(self.archive.read_bytes(), second.read_bytes())
        self.assertEqual(result, verify_archive(self.archive))
        with zipfile.ZipFile(self.archive) as arc:
            self.assertNotIn(f"{PREFIX}/.agents/skills/beyondwords/SKILL.md", arc.namelist())
            self.assertEqual(hashlib.sha256(arc.read(f"{PREFIX}/LICENSE")).digest(),
                             hashlib.sha256((ROOT / "LICENSE").read_bytes()).digest())
        with self.assertRaises(FileExistsError):
            self.make()

    def test_offline_clean_install_and_no_overwrite(self):
        extracted = self.extract()
        project = self.tmp / "project"
        project.mkdir()
        destination = install(project, extracted)
        execution = subprocess.run(
            [sys.executable, "-m", "moizbook.release_gate"], cwd=destination / "runtime",
            capture_output=True, check=True, text=True, env={**os.environ, "PYTHONPATH": ""},
        )
        self.assertEqual(execution.stdout.strip(), "portable runtime OK")
        self.assertTrue((destination / "LICENSE").is_file())
        self.assertFalse((project / ".agents" / "skills" / "beyondwords").exists())
        with self.assertRaises(FileExistsError):
            install(project, extracted)

    def test_changed_extracted_source_rejected(self):
        extracted = self.extract()
        (extracted / "moizbook" / "release_gate.py").write_bytes(b"modified")
        with self.assertRaisesRegex(ValueError, "checksum"):
            install(self.tmp, extracted)
        self.assertFalse((self.tmp / ".agents").exists())

    def test_unlisted_or_unsafe_archive_member_rejected(self):
        self.make()
        with zipfile.ZipFile(self.archive, "a") as arc:
            arc.writestr(f"{PREFIX}/../../outside", "untrusted")
        with self.assertRaisesRegex(ValueError, "unlisted"):
            verify_archive(self.archive)

    def test_runtime_secret_and_symlink_rejected(self):
        secret = self.root / "moizbook" / ".env"
        secret.write_text("DUMMY_SECRET=value\n")
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            self.make()
        secret.unlink()
        draft = self.root / "moizbook" / "manuscript.md"
        draft.write_text("private manuscript fixture")
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            self.make()
        draft.unlink()
        try:
            (self.root / "moizbook" / "linked.py").symlink_to(self.tmp / "outside.py")
        except (OSError, NotImplementedError):
            self.skipTest("Creating a symlink on this test host is unavailable")
        with self.assertRaisesRegex(ValueError, "Symlink"):
            self.make()

    def test_version_and_missing_active_runtime_rejected(self):
        with self.assertRaisesRegex(ValueError, "Invalid Moizbook release manifest"):
            build(self.archive, "2.0.0", self.root)
        (self.root / "moizbook" / "sales_ledger.py").unlink()
        with self.assertRaisesRegex(ValueError, "sales_ledger"):
            self.make()


if __name__ == "__main__":
    unittest.main(verbosity=2)
