"""Build an offline EPUB 3 draft from plain text Markdown. No accounts or publishing."""
import argparse
from datetime import datetime, timezone
import hashlib
from html import escape
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

XHTML = "http://www.w3.org/1999/xhtml"
CONTAINER = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>"""
MAX = 1_000_000

def inline(s):
    e = escape(s, quote=True)
    e = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", e)
    return re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", e)

def sections(md):
    if any((ord(ch) < 32 and ch not in "\t\n\r") or ord(ch) in (0xfffe,0xffff) for ch in md):
        raise ValueError("Manuscript contains unsupported control characters.")
    if re.search(r"(?m)^\s*(?:```|~~~|\||\d+[.)] |[-*+] |>)|[^\s]\]\(|<\s*/?[a-zA-Z]|\x60",md):
        raise ValueError("This text-only route does not support raw HTML, links, code, tables, lists or quotes.")
    title, current, out = None, None, []
    for block in re.split(r"\n\s*\n", md.strip()):
        lines = block.splitlines()
        while lines and lines[0].startswith("#"):
            line = lines.pop(0).strip()
            m = re.fullmatch(r"(#{1,3}) ([^#].{0,149})", line)
            if not m:
                raise ValueError("Only H1 title, H2 chapters and H3 subheadings are supported.")
            tag, label = m.groups()
            if tag == "#":
                if title is not None:
                    raise ValueError("Expected exactly one H1 book title.")
                title = label
            elif title is None:
                raise ValueError("Begin with the H1 book title.")
            elif tag == "##":
                current = (label, [])
                out.append(current)
            elif current:
                current[1].append(f"<h2>{inline(label)}</h2>")
            else:
                raise ValueError("Subheading outside a chapter.")
        if any(line.lstrip().startswith("#") for line in lines):
            raise ValueError("Put a blank line before each heading.")
        if lines:
            if current is None:
                raise ValueError("Place all prose under H2 chapters.")
            current[1].append(f"<p>{inline(' '.join(line.strip() for line in lines))}</p>")
    if not title or len(out) < 2 or any(not any(p.startswith("<p>") for p in body) for _, body in out):
        raise ValueError("Provide one H1 title and at least two nonempty H2 chapters.")
    return title, out

def xhtml(title, body, lang):
    return f"""<?xml version="1.0" encoding="utf-8"?>
<html xmlns="{XHTML}" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{lang}" lang="{lang}">
<head><title>{escape(title)}</title></head><body>{body}</body></html>"""

def build_epub(manuscript, output, author, language):
    if (not isinstance(author,str) or not author.strip() or len(author) > 150
        or any(ord(c) < 32 or ord(c) in (0xfffe,0xffff) for c in author)
        or not re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*",language)):
        raise ValueError("Provide a valid author and language tag.")
    source, output = Path(manuscript), Path(output)
    if output.suffix.lower() != ".epub":
        raise ValueError("Output filename must end in .epub.")
    with source.open("rb") as f:
        data = f.read(MAX + 1)
    if len(data) > MAX:
        raise ValueError("Manuscript exceeds 1 MB text-only route limit.")
    title, chapters = sections(data.decode("utf-8-sig"))
    uid = hashlib.sha256(data+b"\0"+author.encode()+b"\0"+language.encode()).hexdigest()
    date = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest, spine, nav, content = [],[],[],{}
    for i,(heading,body) in enumerate(chapters, 1):
        key=f"chapter{i}"
        manifest.append(f'<item id="{key}" href="{key}.xhtml" media-type="application/xhtml+xml"/>')
        spine.append(f'<itemref idref="{key}"/>')
        nav.append(f'<li><a href="{key}.xhtml">{escape(heading)}</a></li>')
        content[f"OEBPS/{key}.xhtml"] = xhtml(heading, f"<h1>{inline(heading)}</h1>" + "".join(body),language)
    content["OEBPS/nav.xhtml"] = xhtml("Contents", '<nav epub:type="toc" id="toc"><h1>Contents</h1><ol>'+"".join(nav)+"</ol></nav>",language)
    content["OEBPS/content.opf"] = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="uid">urn:sha256:{uid}</dc:identifier>
<dc:title>{escape(title)}</dc:title><dc:creator>{escape(author)}</dc:creator><dc:language>{language}</dc:language>
<meta property="dcterms:modified">{date}</meta></metadata><manifest>
<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>{"".join(manifest)}
</manifest><spine>{"".join(spine)}</spine></package>"""
    with ZipFile(output, "x", ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/epub+zip", ZIP_STORED)
        z.writestr("META-INF/container.xml", CONTAINER)
        for name, text in sorted(content.items()):
            z.writestr(name, text)
    return len(chapters)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manuscript", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--author", required=True)
    p.add_argument("--language", default="en")
    a=p.parse_args()
    try:
        count=build_epub(a.manuscript,a.output,a.author,a.language)
    except (OSError, ValueError) as e:
        p.exit(1, f"{e}\n")
    print(f"Local EPUB draft: {count} chapters. Visual review and EPUBCheck not run.")

if __name__ == "__main__":
    main()
