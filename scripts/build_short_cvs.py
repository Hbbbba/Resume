#!/usr/bin/env python3
"""Build the one- and two-page Chinese resumes from content.yml.

The English ones (site/cv_en_1page.pdf, site/cv_en_2page.pdf) are finished PDFs
kept in the repository. No script writes them; replace the files to update them.
"""
from pathlib import Path
from html import escape
import yaml
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, PageBreak
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
DATA = yaml.safe_load((ROOT / 'content.yml').read_text(encoding='utf-8'))
chinese_font = next(p for p in [Path('C:/Windows/Fonts/simsun.ttc'),
                               Path('/usr/share/fonts/truetype/arphic/uming.ttc')] if p.exists())
pdfmetrics.registerFont(TTFont('Chinese', str(chinese_font), subfontIndex=0))
pdfmetrics.registerFontFamily('Chinese', normal='Chinese', bold='Chinese', italic='Chinese', boldItalic='Chinese')

def text(v):
    """Chinese text, escaped, without the ** marks (the font has no bold)."""
    v = v.get('zh', v.get('en', '')) if isinstance(v, dict) else str(v)
    return escape(v).replace('**', '').replace('–', '-').replace('—', '-')

def build(pages):
    size = 9.4 if pages == 1 else 10.5
    normal = ParagraphStyle('body', fontName='Chinese', fontSize=size, leading=size * (1.17 if pages == 1 else 1.22),
                            spaceAfter=1.5 if pages == 1 else 4, wordWrap='CJK')
    title = ParagraphStyle('name', parent=normal, fontSize=23, leading=27, alignment=TA_CENTER)
    contact = ParagraphStyle('contact', parent=normal, fontSize=9.5, leading=12, alignment=TA_CENTER)
    section = ParagraphStyle('section', parent=normal, fontSize=11.5, leading=15,
                             spaceBefore=6 if pages == 1 else 8, spaceAfter=5, borderWidth=0.4,
                             borderColor=colors.HexColor('#bcc7d3'), borderPadding=3,
                             backColor=colors.HexColor('#f1f4f7'), keepWithNext=True)
    heading = ParagraphStyle('heading', parent=normal, keepWithNext=True)
    bullet = ParagraphStyle('bullet', parent=normal, leftIndent=9, firstLineIndent=-7)
    story = []
    def p(s, style=normal):
        story.append(Paragraph(s, style))
    def bullets(items):
        for s in items:
            p('- ' + text(s), bullet)
    def job(e, with_details=True):
        p(f"{text(e['organization'])} | {text(e['role'])} | {text(e['period'])}", heading)
        if with_details:
            bullets(e['details'])
    profile = DATA['profile']['zh']
    p(text(profile['name']), title)
    p(('系统软件与网络' if pages == 1 else '网络系统与机器学习') + ' | 南加州大学博士研究生', contact)
    p(text(profile['seeking']), contact)
    p('Los Angeles, CA | +1 (612) 456-3527 | <link href="mailto:hubin@usc.edu">hubin@usc.edu</link>'
      ' | <link href="https://Hbbbba.github.io/Resume/">Hbbbba.github.io/Resume</link>', contact)
    p('教育经历', section)
    for index in [0, 2, 4]:
        e = DATA['education'][index]
        p(f"{text(e['institution'])} | {text(e['degree'])} | {text(e['period'])}")
        if index == 0:
            p('导师：钱风教授。2022 年 8 月在明尼苏达大学开始攻读博士，2023 年 8 月随导师转至南加州大学。')
    p('技术技能', section)
    for s in DATA['skills']:
        p(f"{text(s['label'])}：{text(s['items'])}")
    p('工程与科研经历' if pages == 1 else '科研与工程经历', section)
    job(DATA['experience'][0], with_details=pages == 2)
    for project in DATA['projects']:
        side = text(project.get('role', ''))
        if project.get('url'):
            side += f"{'，' if side else ''}<link href=\"{project['url']}\">{text(project['paper'])}</link>"
        p(f"{text(project['title'])} | {side}", heading)
        bullets(project['details'][:2] if pages == 1 else project['details'])
    for e in DATA['experience'][1:] + DATA['industry_experience']:
        job(e)
    p('代表论文' if pages == 1 else '论文', section)
    for pub in DATA['publications']:
        # One page: only HotMobile, NSDI and ICNP; the others are linked under projects or left out.
        url = pub.get('url') or 'https://doi.org/' + pub['doi']
        venue = text(pub['venue'])
        if pages == 1:
            venue = venue.split('(')[-1].rstrip(')')
            if venue not in ('HotMobile', 'NSDI', 'ICNP'):
                continue
        authors = ', '.join(pub['authors'])
        note = '，' + text(pub['note']) if pub.get('note') else ''
        p(f"{authors + '. ' if pages == 2 else ''}<link href=\"{url}\">{text(pub['title'])}</link>. "
          f"{venue}, {pub['year']}{note}")
    p('教学与荣誉', section)
    bullets(DATA['teaching'])
    p('；'.join(text(a) for a in DATA['honors_awards'][:3]))
    out = ROOT / 'site' / f'cv_zh_{pages}page.pdf'
    def footer(canvas, doc):
        if pages == 2:
            canvas.setFont('Chinese', 9)
            canvas.setFillColor(colors.HexColor('#657080'))
            canvas.drawString(39, 25, profile['name'])
            canvas.drawRightString(573, 25, f'{doc.page} / {pages}')
    doc = SimpleDocTemplate(str(out), pagesize=letter, rightMargin=39, leftMargin=39,
                            topMargin=31, bottomMargin=35, title=f'{profile["name"]} - {pages}-page resume',
                            author='Bin Hu')
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    actual = len(PdfReader(out).pages)
    if actual != pages:
        raise ValueError(f'{out.name}: expected {pages} pages, got {actual}; edit content or spacing.')
    print(f'{out}: {actual} page(s)')

if __name__ == '__main__':
    (ROOT / 'site').mkdir(exist_ok=True)
    for count in [1, 2]:
        build(count)
