from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from export_epub import build_epub, sections
from release_gate import file_format_ok

FIXTURE = "# A & B\n\n## One\n\nA **real** first text section.\n\n### Details\n\nExample.\n\n## Two\n\nA second text section.\n"

class ExportTests(unittest.TestCase):
    def test_real_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); md=root/"a.md"; target=root/"b.epub"
            md.write_text(FIXTURE,encoding="utf-8")
            self.assertEqual(build_epub(md,target,"Author & editor","en-PK"),2)
            self.assertTrue(file_format_ok(target))
            with zipfile.ZipFile(target) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(z.infolist()[0].filename,"mimetype")
                doc=ET.fromstring(z.read("OEBPS/content.opf"))
                self.assertEqual(doc.find(".//{*}title").text,"A & B")
                self.assertEqual(doc.find(".//{*}creator").text,"Author & editor")
                self.assertEqual(len(doc.findall(".//{*}itemref")),2)
                nav=ET.fromstring(z.read("OEBPS/nav.xhtml"))
                for item in nav.findall(".//{*}a"):
                    actual=ET.fromstring(z.read("OEBPS/"+item.attrib["href"]))
                    self.assertEqual(actual.find(".//{*}h1").text,item.text)
                self.assertIn(b"<strong>real</strong>",z.read("OEBPS/chapter1.xhtml"))
            with self.assertRaises(FileExistsError):
                build_epub(md,target,"Example","en")

    def test_unsupported_and_empty_refused(self):
        for bad in ("# Title",FIXTURE+"\n- list item",FIXTURE+"\n<script>x</script>",FIXTURE+"\n[a](https://example.com)",FIXTURE+"\n\x00"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                sections(bad)
