import copy
import hashlib
import tempfile
import unittest
import json
from zipfile import ZipFile
from pathlib import Path
from release_gate import validate, CHECKS, load_manifest
from gumroad_packet import build_packet

class ReleaseGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        assets = {"book.pdf": b"%PDF-1.7\n%%EOF\n", "cover.png": b"\x89PNG\r\n\x1a\nfixture"}
        for name, data in assets.items():
            (self.root / name).write_bytes(data)
        files = {name: hashlib.sha256(data).hexdigest() for name, data in assets.items()}
        listing = {"title":"Fictional test", "description":"Offline fixture only", "currency":"USD", "price_cents":900, "ai_use":"none"}
        roles = {"book.pdf":"book","cover.png":"cover"}
        base = {"files":files, "platform":"gumroad","listing":listing,"roles":roles}
        self.record = {**base, "approvals": {
            k: {**copy.deepcopy(base), "status":"approved","reviewer":"test reviewer","evidence":"synthetic test only","human_review":True} for k in CHECKS}}

    def test_complete(self):
        self.assertEqual(validate(self.record, self.root), [])
    def test_changed_file(self):
        (self.root / "book.pdf").write_bytes(b"%PDF-1.7\nmodified\n%%EOF\n")
        self.assertIn("Changed file: book.pdf", validate(self.record, self.root))
    def test_missing_review(self):
        del self.record["approvals"]["editorial"]
        self.assertTrue(validate(self.record, self.root))
    def test_no_human(self):
        for role in ("reader_test", "owner_approval"):
            self.record["approvals"][role]["human_review"] = False
            self.assertIn(f"Human review required: {role}", validate(self.record, self.root))
    def test_platform(self):
        for name in ("amazon","draft2digital","kobo",[],{}):
            self.record["platform"] = name
            self.assertIn("Unsupported or prohibited platform", validate(self.record, self.root))
    def test_amazon_distribution(self):
        self.record["amazon_distribution_disabled"] = False
        self.assertIn("Amazon distribution is prohibited", validate(self.record, self.root))
    def test_escape(self):
        self.record["files"]["../outside.pdf"] = "fake"
        self.assertIn("Invalid file: ../outside.pdf", validate(self.record, self.root))
    def test_missing_files(self):
        self.record["files"] = {}
        self.assertTrue(validate(self.record, self.root))
    def test_change_price(self):
        self.record["listing"]["price_cents"] = 1000
        self.assertIn("Missing or stale approval: owner_approval", validate(self.record, self.root))
    def test_digest_imitates_wrong_file_type(self):
        (self.root / "book.pdf").write_bytes(b"not a PDF")
        self.assertIn("Invalid file: book.pdf", validate(self.record, self.root))
    def test_duplicate_key(self):
        path = self.root / "manifest.json"
        path.write_text('{"platform":"amazon","platform":"gumroad"}',encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            load_manifest(path)
    def test_symlink(self):
        (self.root / "book.pdf").rename(self.root / "copy.pdf")
        try:
            (self.root / "book.pdf").symlink_to(self.root / "copy.pdf")
        except (NotImplementedError, OSError):
            self.skipTest("Host does not allow symlinks")
        self.assertIn("Invalid file: book.pdf", validate(self.record, self.root))
    def test_bool_price_rejected(self):
        self.record["listing"]["price_cents"] = True
        self.assertIn("Missing or invalid exact listing metadata", validate(self.record, self.root))

    def test_handoff_excludes_private_evidence_and_separates_assets(self):
        path = self.root / "manifest.json"
        path.write_text(json.dumps(self.record), encoding="utf-8")
        output = self.root / "handoff.zip"
        build_packet(path, output)
        with ZipFile(output) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(set(z.namelist()), {"buyer-files/book.pdf","listing-assets/cover.png","listing.json","HANDOFF.txt"})
            data = z.read("listing.json").decode()
            self.assertIn('"price_cents": 900', data)
            self.assertNotIn("test reviewer", data)
        with self.assertRaises(ValueError):
            build_packet(path, output)

    def test_handoff_fails_closed(self):
        self.record["approvals"].clear()
        path = self.root / "manifest.json"
        path.write_text(json.dumps(self.record), encoding="utf-8")
        output = self.root / "handoff.zip"
        with self.assertRaisesRegex(ValueError, "gate failed"):
            build_packet(path, output)
        self.assertFalse(output.exists())
