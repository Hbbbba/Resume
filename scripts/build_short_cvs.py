#!/usr/bin/env python3
"""Build the one- and two-page Chinese resumes.

Their text is in resumes/cv_zh_1page.txt and resumes/cv_zh_2page.txt: "|" separates
the parts of a heading line, "•" starts a bullet and "1." a paper. The links to the papers come
from content.yml.

The English ones (site/cv_en_1page.pdf, site/cv_en_2page.pdf) are finished PDFs
kept in the repository. No script writes them; replace the files to update them.

Needs NotoSerifCJK-Regular.ttc and NotoSerifCJK-Bold.ttc (Ubuntu package
fonts-noto-cjk). Set CJK_FONT_DIR if they are in another folder.
"""
from io import BytesIO
from pathlib import Path
from html import escape
import os
import re
import yaml
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTCollection, newTable
from reportlab import rl_config
from reportlab.lib import colors, textsplit
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import paragraph
from reportlab.platypus import SimpleDocTemplate, HRFlowable, Paragraph
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
DATA = yaml.safe_load((ROOT / 'content.yml').read_text(encoding='utf-8'))
FONT_DIR = Path(os.environ.get('CJK_FONT_DIR', '/usr/share/fonts/opentype/noto'))
TEXT = {n: (ROOT / 'resumes' / f'cv_zh_{n}page.txt').read_text(encoding='utf-8') for n in (1, 2)}
CHARACTERS = {chr(c) for c in range(32, 127)} | set((ROOT / 'content.yml').read_text(encoding='utf-8') + TEXT[1] + TEXT[2])

def truetype(weight):
    """Noto Serif CJK SC as a TrueType font with the characters used here.

    ReportLab cannot read the PostScript outlines in the original file.
    """
    path = FONT_DIR / f'NotoSerifCJK-{weight}.ttc'
    if not path.exists():
        raise SystemExit(f'{path} not found. Install fonts-noto-cjk or set CJK_FONT_DIR.')
    font = next(f for f in TTCollection(path, lazy=True).fonts
                if f['name'].getDebugName(1).startswith('Noto Serif CJK SC'))
    subsetter = Subsetter(Options(layout_features=[], notdef_outline=True))
    subsetter.populate(unicodes=[ord(c) for c in CHARACTERS])
    subsetter.subset(font)
    glyphs, order = font.getGlyphSet(), font.getGlyphOrder()
    outlines = {}
    for name in order:
        pen = TTGlyphPen(None)
        glyphs[name].draw(Cu2QuPen(pen, 1.0, reverse_direction=True))
        outlines[name] = pen.glyph()
    font['loca'] = newTable('loca')
    font['glyf'] = glyf = newTable('glyf')
    glyf.glyphOrder, glyf.glyphs = order, outlines
    maxp = font['maxp']
    maxp.tableVersion = 0x00010000
    for field in ('maxZones', 'maxTwilightPoints', 'maxStorage', 'maxFunctionDefs', 'maxInstructionDefs',
                  'maxStackElements', 'maxSizeOfInstructions', 'maxComponentElements'):
        setattr(maxp, field, 0)
    font['post'].formatType = 3.0
    for tag in ('CFF ', 'VORG'):
        if tag in font:
            del font[tag]
    font.sfntVersion = '\x00\x01\x00\x00'
    out = BytesIO()
    font.save(out)
    out.seek(0)
    return out

pdfmetrics.registerFont(TTFont('Chinese', truetype('Regular')))
pdfmetrics.registerFont(TTFont('Chinese-Bold', truetype('Bold')))
pdfmetrics.registerFontFamily('Chinese', normal='Chinese', bold='Chinese-Bold', italic='Chinese', boldItalic='Chinese-Bold')
rl_config.canvas_basefontname = 'Chinese'

# ReportLab does not know that these marks may not start a line either.
for module in (textsplit, paragraph):
    module.ALL_CANNOT_START += '，；：）'

SECTIONS = {'研究方向', '教育经历', '经历', '研究经历', '技能', '论文、教学与奖项', '论文', '实习、教学与奖项'}
PAPERS = {re.sub(' 海报$', '', x['label']['zh']): x['url']
          for item in DATA['research'] + DATA['wireless'] for x in item.get('papers', [])}

def link(url, label):
    return f'<link href="{escape(url)}">{label}</link>'

def linked(s):
    """Escaped text with links on the papers and the page address."""
    s = escape(s, quote=False)
    s = re.sub('(?<!ACM )(' + '|'.join(PAPERS) + ')', lambda m: link(PAPERS[m[1]], m[1]), s)
    return s.replace('hbbbba.github.io/Resume', link(DATA['profile']['zh']['links']['website'], 'hbbbba.github.io/Resume'))

def paper(s):
    """A paper of the list, with the name in bold and a link on the venue."""
    text, venue = s.rstrip('.').rsplit('. ', 1)
    url = next(u for name, u in PAPERS.items() if name in venue)
    return escape(text, quote=False).replace('Bin Hu', '<b>Bin Hu</b>') + '. ' + link(url, venue) + '.'

def line_text(line):
    """Text of a wrapped line, with or without markup."""
    if hasattr(line, 'words'):
        return ''.join(w.text for w in line.words)
    return ''.join(w if isinstance(w, str) else w.text for w in line[1])

WORDS = {'链路', '确定', '减少', '工业', '蜂窝', '严重', '遮挡'}

def paragraph_with_good_breaks(markup, style, width, **options):
    """Narrow the paragraph a little to avoid bad line ends.

    These are a last line of only a few characters, an opening bracket at the end
    of a line, a venue separated from its year, and a break inside a word of WORDS.
    """
    best = None
    for indent in range(0, 130, 2):
        p = Paragraph(markup, ParagraphStyle(style.name, parent=style, rightIndent=indent), **options)
        p.wrap(width, 1000)
        lines = p.blPara.lines
        texts = [line_text(x).strip() for x in lines]
        space = lines[-1].extraSpace if hasattr(lines[-1], 'extraSpace') else lines[-1][0]
        faults = sum(x.endswith('（') or x[-1:] + y[:1] in WORDS or bool(re.search('[A-Za-z]$', x) and re.match(r'20\d\d', y))
                     for x, y in zip(texts, texts[1:]))
        if len(lines) > 1 and width - style.leftIndent - indent - space < 6 * style.fontSize:
            faults += 2
        if best is None or faults < best[0]:
            best = faults, p
        if not faults:
            break
    return best[1]

def build(pages):
    one = pages == 1
    size = 9 if one else 9.7
    normal = ParagraphStyle('body', fontName='Chinese', fontSize=size, leading=size * (1.19 if one else 1.24),
                            spaceAfter=1 if one else 2, wordWrap='CJK')
    title = ParagraphStyle('name', parent=normal, fontName='Chinese-Bold', fontSize=19, leading=24)
    section = ParagraphStyle('section', parent=normal, fontName='Chinese-Bold', fontSize=size + 1.8, leading=(size + 1.8) * 1.25,
                             spaceBefore=4 if one else 9, spaceAfter=0, keepWithNext=True)
    heading = ParagraphStyle('heading', parent=normal, spaceBefore=1.5 if one else 4, keepWithNext=True)
    job = ParagraphStyle('job', parent=heading, spaceBefore=1.5 if one else 7)
    bullet = ParagraphStyle('bullet', parent=normal, leftIndent=12, bulletIndent=12 - 1.7 * size,
                            bulletFontName='Chinese-Bold', bulletFontSize=size)  # the dot is a full-width character
    side = 41 if one else 44
    numbered = ParagraphStyle('numbered', parent=normal, leftIndent=16, bulletIndent=3, bulletFontName='Chinese', bulletFontSize=size)
    width = letter[0] - 2 * side - 12  # page margins and frame padding
    story = []
    def p(s, style=normal):
        story.append(paragraph_with_good_breaks(s, style, width))
    def sec(s):
        p(s, section)
        rule = HRFlowable(width='100%', thickness=0.8, color=colors.black, spaceBefore=1, spaceAfter=3)
        rule.keepWithNext = True
        story.append(rule)
    lines = [s.strip() for s in TEXT[pages].splitlines() if s.strip()]
    profile = DATA['profile']['zh']
    email, linkedin = profile['email'][0], profile['links']['linkedin']
    p(lines[0], title)
    shown = linkedin.split('www.')[-1]
    p(linked(lines[1]).replace(email, link('mailto:' + email, email)).replace(shown, link(linkedin, shown)))
    current = ''
    for s, following in zip(lines[2:], lines[3:] + ['']):
        if s in SECTIONS:
            current = s
            sec(s)
        elif s.startswith('•'):
            story.append(paragraph_with_good_breaks(linked(s[1:].strip()), bullet, width, bulletText='•'))
            story[-1].keepWithNext = following.startswith('•')  # no page break inside a project
        elif current == '论文':
            number, rest = s.split(' ', 1)
            story.append(paragraph_with_good_breaks(paper(rest), numbered, width, bulletText=number))
        elif ' | ' in s:
            first, rest = s.split(' | ', 1)
            name, comma, degree = first.partition('，') if current == '教育经历' else (first, '', '')
            p(f'<b>{linked(name)}</b>{comma}{degree} | {linked(rest)}',
              normal if current == '教育经历' else job if re.match(r'20\d\d\.', rest) else heading)
        elif '：' in s and current in ('', '研究方向', '技能'):
            label, items = s.split('：', 1)
            p(f'<b>{label}：</b>{linked(items)}')
        else:
            p(linked(s))
    out = ROOT / 'site' / f'cv_zh_{pages}page.pdf'
    doc = SimpleDocTemplate(str(out), pagesize=letter, rightMargin=side, leftMargin=side,
                            topMargin=32 if one else 40, bottomMargin=30 if one else 32, title='胡斌 - 简历', author='胡斌', creator='')
    doc.build(story)
    actual = len(PdfReader(out).pages)
    if actual != pages:
        raise ValueError(f'{out.name}: expected {pages} pages, got {actual}; edit content or spacing.')
    print(f'{out}: {actual} page(s)')

if __name__ == '__main__':
    (ROOT / 'site').mkdir(exist_ok=True)
    for count in [1, 2]:
        build(count)
