# Builds an epub from the chapters in index.html, using the cover and fonts of an existing epub.
# usage: python3 build_epub.py index.html haris_potri.epub out.epub
import re, sys, zipfile, html as H
from lxml import html as LH, etree
src, base, out = sys.argv[1:4]
s = open(src, encoding='utf-8').read()
body = s[s.index('<h1>\n        Haris Potri'):s.index('</main>')]
parts = re.split(r'(?=<h1 id="ch\d\d")', body)
intro, chapters = parts[0], parts[1:]
assert chapters, "no chapters found"

def x(fragment):
    els = LH.fragments_fromstring(fragment)
    outs = []
    for e in els:
        if isinstance(e, str):
            if e.strip(): outs.append(H.escape(e))
            continue
        outs.append(etree.tostring(e, method='xml', encoding='unicode'))
    return '\n'.join(outs)

def page(title, inner):
    return f"""<?xml version='1.0' encoding='utf-8'?>
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="sq" lang="sq">
<head>
<meta http-equiv="Content-Type" content="text/html; charset=utf-8"/>
<title>{H.escape(title)}</title>
<link rel="stylesheet" type="text/css" href="stylesheet.css"/>
<link rel="stylesheet" type="text/css" href="page_styles.css"/>
</head>
<body>
{inner}
</body>
</html>
"""

css = """body { font-family: "DejaVu Serif", serif; margin: 0 5pt; }
h1 { font-size: 2em; line-height: 1.2; margin: 0.67em 0; }
h2 { font-size: 1.125em; line-height: 1.2; margin: 1em 0; }
p { line-height: 1.2; margin: 1em 0; }
.accent { color: #00648f; }
.center { text-align: center; }
"""

zin = zipfile.ZipFile(base)
base_opf = zin.read('content.opf').decode()
uid = re.search(r'opf:scheme="uuid">([^<]+)<', base_opf).group(1)
author = re.search(r'opf:role="aut">([^<]+)<', base_opf).group(1)
file_as = re.search(r'opf:file-as="([^"]+)"', base_opf).group(1)

files = [('intro.xhtml', 'Haris Potri', x(intro))]
labels = []
for i, ch in enumerate(chapters, 1):
    num = re.search(r'(Kapitulli[^<]*)</span>', ch).group(1).strip()
    sub = re.search(r'<h2 class="center"><strong>(.*?)</strong></h2>', ch).group(1)
    label = f'{i}. ' + H.unescape(re.sub('<[^>]+>', '', sub)).replace('\xa0', ' ')
    labels.append(label)
    files.append((f'ch{i:02d}.xhtml', num, x(ch)))

manifest = '\n'.join(f'    <item id="{n[:-6]}" href="{n}" media-type="application/xhtml+xml"/>' for n, _, _ in files)
spine = '\n'.join(f'    <itemref idref="{n[:-6]}"/>' for n, _, _ in files)
opf = f"""<?xml version='1.0' encoding='utf-8'?>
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
nav = '\n'.join(f"""    <navPoint id="np{i}" playOrder="{i}">
      <navLabel><text>{H.escape(l)}</text></navLabel>
      <content src="ch{i:02d}.xhtml"/>
    </navPoint>""" for i, l in enumerate(labels, 1))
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
with zipfile.ZipFile(out, 'w') as z:
    z.writestr(zipfile.ZipInfo('mimetype'), 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
    for keep in ['META-INF/container.xml', 'titlepage.xhtml', 'cover_image.jpg', 'page_styles.css',
                 'fonts/DejaVu-Serif.ttf', 'fonts/DejaVu-Serif-Bold.ttf']:
        z.writestr(keep, zin.read(keep), compress_type=zipfile.ZIP_DEFLATED)
    z.writestr('stylesheet.css', css, compress_type=zipfile.ZIP_DEFLATED)
    z.writestr('content.opf', opf, compress_type=zipfile.ZIP_DEFLATED)
    z.writestr('toc.ncx', ncx, compress_type=zipfile.ZIP_DEFLATED)
    for n, t, inner in files:
        doc = page(t, inner)
        etree.fromstring(doc.encode())  # must be well-formed XHTML
        z.writestr(n, doc, compress_type=zipfile.ZIP_DEFLATED)
print('\n'.join(labels))
