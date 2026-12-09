import hashlib
import tempfile
import unittest
from pathlib import Path
from release_gate import validate, CHECKS

class ReleaseGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "book.pdf").write_bytes(b"sample")
        files = {"book.pdf": hashlib.sha256(b"sample").hexdigest()}
        self.record = {"platform": "gumroad", "files": files, "approvals": {
            k: {"status": "approved", "reviewer": "test reviewer", "evidence": "synthetic test only", "files": dict(files), "platform": "gumroad", "human_review": True} for k in CHECKS}}

    def test_complete(self):
        self.assertEqual(validate(self.record, self.root), [])
    def test_changed_file(self):
        (self.root / "book.pdf").write_bytes(b"changed")
        self.assertTrue(validate(self.record, self.root))
    def test_missing_review(self):
        del self.record["approvals"]["editorial"]
        self.assertTrue(validate(self.record, self.root))
    def test_no_human(self):
        self.record["approvals"]["reader_test"]["human_review"] = False
        self.assertTrue(validate(self.record, self.root))
    def test_amazon(self):
        self.record["platform"] = "amazon"
        self.assertIn("Unsupported or prohibited platform", validate(self.record, self.root))
    def test_distribution(self):
        self.record["platform"] = "draft2digital"
        self.assertIn("Amazon distribution must be explicitly disabled", validate(self.record, self.root))
    def test_escape(self):
        self.record["files"]["../outside"] = "fake"
        self.assertIn("Invalid file: ../outside", validate(self.record, self.root))
    def test_missing_files(self):
        self.record["files"] = {}
        self.assertTrue(validate(self.record, self.root))

if __name__ == "__main__":
    unittest.main()
