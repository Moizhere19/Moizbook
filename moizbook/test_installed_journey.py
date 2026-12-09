"""Offline integration smoke: fresh files through the real CLI entry points."""
import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
PNG="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aEAoAAAAASUVORK5CYII="
MANUSCRIPT="""# Fictional Basket Handover

## Set up a tray

Choose a clean area and put the empty tray next to the basket. Label the tray before you start sorting. Use a checklist with a clear place for notes and test an example with a colleague during practice.

## Close the shift

Count the objects in the second bin and write the total on the note. Keep rejected tags in their own envelope. If a record is missing, set it aside and tell the next team which observations remain uncertain.
"""
BRIEF={"buyer":"Fictional apprentice","pain":"The trainee loses tally notes during the switch between workstations.","alternatives":[{"name":"Paper tray","tradeoff":"Easy to use but easily misplaced.","source_id":"interview"},{"name":"Numbered reusable labels","tradeoff":"Clear numbering but require a clean place to store.","source_id":"catalog"}],"differentiator":"A printable one-page exercise to practice handovers before a real shift.","validation_plan":"Ask two consenting readers to complete the practice and record errors.","sources":[{"id":"interview","type":"buyer_interview","observed_on":"2026-12-08","private_ref":"fictional-session","finding":"The trainee loses tally notes when moving the tray."},{"id":"catalog","type":"marketplace_listing","observed_on":"2026-12-08","url":"https://example.com/labels","finding":"A fictional catalogue lists numbered tags but no sales."}],"sales_claims":[]}

class Journey(unittest.TestCase):
    def run_module(self, name, *args, rc=0):
        r=subprocess.run([sys.executable,"-m",f"moizbook.{name}",*map(str,args)],cwd=ROOT,capture_output=True,text=True,timeout=15)
        self.assertEqual(r.returncode,rc,r.stdout+r.stderr)
        return r.stdout

    def test_from_editorial_to_local_packet_and_sales(self):
        with tempfile.TemporaryDirectory() as f:
            d=Path(f); md=d/"demo.md"; brief=d/"brief.json"; ebook=d/"draft.epub"; cover=d/"cover.png"
            md.write_text(MANUSCRIPT,encoding="utf-8"); brief.write_text(json.dumps(BRIEF),encoding="utf-8")
            cover.write_bytes(base64.b64decode(PNG))
            self.run_module("editorial",brief,md,"--as-of","2026-12-09")
            self.run_module("export_epub",md,ebook,"--author","Example Author")
            seed=d/"draft.json"; packet=d/"handoff.zip"
            self.run_module("manifest_seed",seed,"--book",ebook.name,"--cover",cover.name,"--title","Fictional Basket Handover","--description","Fictional CLI test","--price-cents","500","--ai-use","none")
            self.run_module("release_gate",seed,rc=1)
            self.run_module("gumroad_packet",seed,packet,rc=1)
            self.assertFalse(packet.exists())
            m=json.loads(seed.read_text())
            for approval in m["approvals"].values():
                approval.update(status="approved",reviewer="Synthetic test only",evidence="Fictional acceptance fixture",human_review=True)
            seed.write_text(json.dumps(m),encoding="utf-8")
            self.assertTrue(json.loads(self.run_module("release_gate",seed))["ready"])
            self.run_module("gumroad_packet",seed,packet)
            with ZipFile(packet) as handoff:
                self.assertIsNone(handoff.testzip())
                self.assertEqual(handoff.read("buyer-files/draft.epub"),ebook.read_bytes())
                self.assertNotIn("Synthetic test only",handoff.read("listing.json").decode())
            source=d/"sales.csv"
            source.write_text("platform,event_id,book_id,date,currency,kind,amount_cents\ngumroad,synthetic-sale,basket,2026-12-09,USD,sale,500\ngumroad,synthetic-cost,basket,2026-12-09,USD,cost,100\n",encoding="utf-8")
            self.assertEqual(json.loads(self.run_module("sales_ledger",source))["by_currency"]["USD"]["contribution_after_logged_costs_cents"],400)
