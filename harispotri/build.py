# Builds the book from chapters/*.md: fills the chapters and chapter links into index.html
# and writes haris_potri.epub (cover, fonts, author and book id come from the existing epub).
#
# usage (from this folder): python3 build.py
#
# Chapter file format, e.g. chapters/13.md (the file number becomes the chapter number):
#
#   # Kapitulli i trembëdhjetë
#   ## Subtitle
#
#   A paragraph. Lines inside a paragraph join up; a blank line starts a new paragraph.
#   *italic*, **bold**, ***bold italic***, [link text](https://example.com)
#   A line ending in a backslash \
#   continues on a new line in the same paragraph.
#
#   \                       <- a paragraph that is only a backslash is an empty line of space
#
#   * * *                   <- a paragraph that is only this is a centred scene break
#
#   **. . . _ _ _ . . .** {.center}
#
#   An English quote. {lang=en}
#
#   {.center} centres a paragraph and {lang=en} marks its language; both go at the end of it.

import html
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE / 'index.html'
CHAPTERS = HERE / 'chapters'
EPUB = HERE / 'haris_potri.epub'

CHAPTERS_START, CHAPTERS_END = '<!-- chapters: built from chapters/*.md -->', '<!-- /chapters -->'
LINKS_START, LINKS_END = '<!-- chapter links: built from chapters/*.md -->', '<!-- /chapter links -->'


def fail(msg):
    sys.exit(f'build.py: {msg}')


def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)',
                  lambda m: f'<a href="{m.group(2)}" target="_blank" class="accent">{m.group(1)}</a>', text)
    text = re.sub(r'\*\*\*(.+?)\*\*\*', r'<strong><em>\1</em></strong>', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(r'\*(.+?)\*', r'<em>\1</em>', text)
    return text


def paragraph(block):
    if block.strip() == '* * *':
        return '<p class="center">* * *</p>'
    attrs = []
    m = re.search(r'\s*\{([^{}]*)\}\s*$', block)
    if m:
        block = block[:m.start()]
        for item in m.group(1).split():
            if item.startswith('.'):
                attrs.append(f'class="{item[1:]}"')
            elif '=' in item:
                key, value = item.split('=', 1)
                attrs.append(f'{key}="{value}"')
            else:
                fail(f'unknown attribute "{item}" in: {block[:60]}')
    open_tag = '<p' + ''.join(' ' + a for a in attrs) + '>'
    if block.strip() == '\\':
        return open_tag + '<br/></p>'
    lines = [line.strip() for line in block.strip().split('\n')]
    out = ''
    for i, line in enumerate(lines):
        if line.endswith('\\') and i < len(lines) - 1:
            out += inline(line[:-1].rstrip()) + '<br/>\n'
        else:
            out += inline(line) + ('' if i == len(lines) - 1 else ' ')
    return open_tag + out + '</p>'


def chapter(path, number):
    text = path.read_text(encoding='utf-8').replace('\r\n', '\n')
    blocks = [b for b in re.split(r'\n\s*\n', text.strip()) if b.strip()]
    if len(blocks) < 2 or not blocks[0].startswith('# ') or not blocks[1].startswith('## '):
        fail(f'{path.name} must start with "# Kapitulli …" and then "## subtitle", each followed by a blank line')
    title = blocks[0][2:].strip()
    subtitle = blocks[1][3:].strip()
    cid = f'ch{number:02d}'
    parts = [f'<h1 id="{cid}"><span class="accent">{html.escape(title, quote=False)}</span></h1>',
             f'<h2 class="center"><strong>{inline(subtitle)}</strong></h2>']
    parts += [paragraph(b) for b in blocks[2:]]
    return dict(id=cid, number=number, title=title, subtitle=subtitle, html='\n'.join(parts))


def load_chapters():
    files = sorted(CHAPTERS.glob('*.md'))
    if not files:
        fail('no chapters/*.md files found')
    chapters = []
    for expected, path in enumerate(files, 1):
        if not path.stem.isdigit() or int(path.stem) != expected:
            fail(f'chapter files must be numbered 01.md, 02.md, … without gaps; found {path.name} at position {expected}')
        chapters.append(chapter(path, expected))
    return chapters


def replace_between(page, start, end, content, indent):
    if page.count(start) != 1 or page.count(end) != 1:
        fail(f'index.html must contain "{start}" and "{end}" once each')
    a = page.index(start) + len(start)
    b = page.index(end)
    body = '\n'.join(indent + line if line else line for line in content.split('\n'))
    return page[:a] + '\n' + body + '\n' + indent + page[b:]


def build_page(chapters):
    page = PAGE.read_text(encoding='utf-8')
    page = replace_between(page, CHAPTERS_START, CHAPTERS_END,
                           '\n\n'.join(c['html'] for c in chapters), '    ')
    page = replace_between(page, LINKS_START, LINKS_END,
                           '\n'.join(f'<a href="#{c["id"]}">{c["number"]}</a>' for c in chapters), '    ')
    PAGE.write_text(page, encoding='utf-8')
    return page


def xhtml(title, inner):
    return f"""<?xml version='1.0' encoding='utf-8'?>
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="sq" lang="sq">
<head>
<meta http-equiv="Content-Type" content="text/html; charset=utf-8"/>
<title>{html.escape(title)}</title>
<link rel="stylesheet" type="text/css" href="stylesheet.css"/>
<link rel="stylesheet" type="text/css" href="page_styles.css"/>
</head>
<body>
{inner}
</body>
</html>
"""


EPUB_CSS = """body { font-family: "DejaVu Serif", serif; margin: 0 5pt; }
h1 { font-size: 2em; line-height: 1.2; margin: 0.67em 0; }
h2 { font-size: 1.125em; line-height: 1.2; margin: 1em 0; }
p { line-height: 1.2; margin: 1em 0; }
.accent { color: #00648f; }
.center { text-align: center; }
"""


def build_epub(page, chapters):
    intro = page[page.index('<main id="book">') + len('<main id="book">'):page.index(CHAPTERS_START)].strip()
    base = zipfile.ZipFile(EPUB)
    opf = base.read('content.opf').decode()
    uid = re.search(r'opf:scheme="uuid">([^<]+)<', opf).group(1)
    author = re.search(r'opf:role="aut">([^<]+)<', opf).group(1)
    file_as = re.search(r'opf:file-as="([^"]+)"', opf).group(1)

    files = [('intro.xhtml', 'Haris Potri', intro)]
    files += [(f'{c["id"]}.xhtml', c['title'], c['html']) for c in chapters]

    manifest = '\n'.join(f'    <item id="{n[:-6]}" href="{n}" media-type="application/xhtml+xml"/>' for n, _, _ in files)
    spine = '\n'.join(f'    <itemref idref="{n[:-6]}"/>' for n, _, _ in files)
    new_opf = f"""<?xml version='1.0' encoding='utf-8'?>
<package xmlns="http://www.idpf.org/2007/opf" version="2.0" unique-identifier="uuid_id">
  <metadata xmlns:opf="http://www.idpf.org/2007/opf" xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:language>sq</dc:language>
    <dc:title>Haris Potri</dc:title>
    <dc:creator opf:file-as="{file_as}" opf:role="aut">{author}</dc:creator>
    <dc:identifier id="uuid_id" opf:scheme="uuid">{uid}</dc:identifier>
    <dc:publisher>self</dc:publisher>
    <meta name="cover" content="cover"/>
  </metadata>
  <manifest>
    <item id="cover" href="cover_image.jpg" media-type="image/jpeg"/>
    <item id="titlepage" href="titlepage.xhtml" media-type="application/xhtml+xml"/>
{manifest}
    <item id="font1" href="fonts/DejaVu-Serif-Bold.ttf" media-type="application/x-font-truetype"/>
    <item id="font" href="fonts/DejaVu-Serif.ttf" media-type="application/x-font-truetype"/>
    <item id="page_css" href="page_styles.css" media-type="text/css"/>
    <item id="css" href="stylesheet.css" media-type="text/css"/>
    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>
  </manifest>
  <spine toc="ncx">
    <itemref idref="titlepage"/>
{spine}
  </spine>
  <guide>
    <reference type="cover" href="titlepage.xhtml" title="Title page"/>
  </guide>
</package>
"""
    nav = '\n'.join(f"""    <navPoint id="np{c['number']}" playOrder="{c['number']}">
      <navLabel><text>{html.escape(f"{c['number']}. {c['subtitle']}")}</text></navLabel>
      <content src="{c['id']}.xhtml"/>
    </navPoint>""" for c in chapters)
    ncx = f"""<?xml version='1.0' encoding='utf-8'?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1" xml:lang="sq">
  <head>
    <meta name="dtb:uid" content="{uid}"/>
    <meta name="dtb:depth" content="1"/>
    <meta name="dtb:totalPageCount" content="0"/>
    <meta name="dtb:maxPageNumber" content="0"/>
  </head>
  <docTitle><text>Haris Potri</text></docTitle>
  <navMap>
{nav}
  </navMap>
</ncx>
"""
    tmp = EPUB.with_suffix('.epub.tmp')
    with zipfile.ZipFile(tmp, 'w') as z:
        z.writestr(zipfile.ZipInfo('mimetype'), 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
        for keep in ['META-INF/container.xml', 'titlepage.xhtml', 'cover_image.jpg', 'page_styles.css',
                     'fonts/DejaVu-Serif.ttf', 'fonts/DejaVu-Serif-Bold.ttf']:
            z.writestr(keep, base.read(keep), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr('stylesheet.css', EPUB_CSS, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr('content.opf', new_opf, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr('toc.ncx', ncx, compress_type=zipfile.ZIP_DEFLATED)
        for name, title, inner in files:
            doc = xhtml(title, inner)
            try:
                ET.fromstring(doc.encode())
            except ET.ParseError as e:
                fail(f'{name} is not well-formed XHTML ({e}); check the markup in that chapter')
            z.writestr(name, doc, compress_type=zipfile.ZIP_DEFLATED)
    base.close()
    os.replace(tmp, EPUB)


def main():
    chapters = load_chapters()
    page = build_page(chapters)
    build_epub(page, chapters)
    print(f'{len(chapters)} chapters → index.html, haris_potri.epub')
    for c in chapters:
        print(f'  {c["number"]:>2}. {c["subtitle"]}')


if __name__ == '__main__':
    main()
