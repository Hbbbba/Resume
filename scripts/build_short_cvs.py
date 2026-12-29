#!/usr/bin/env python3
"""Build the one- and two-page Chinese resumes from content.yml.

The English ones (site/cv_en_1page.pdf, site/cv_en_2page.pdf) are finished PDFs
kept in the repository. No script writes them; replace the files to update them.
"""
from pathlib import Path
from html import escape
import yaml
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
chinese_font = next(p for p in [Path('C:/Windows/Fonts/simsun.ttc'),
                               Path('/usr/share/fonts/truetype/arphic/uming.ttc')] if p.exists())
pdfmetrics.registerFont(TTFont('Chinese', str(chinese_font), subfontIndex=0))
pdfmetrics.registerFontFamily('Chinese', normal='Chinese', bold='Chinese', italic='Chinese', boldItalic='Chinese')

# ReportLab does not know that these marks may not start a line either.
for module in (textsplit, paragraph):
    module.ALL_CANNOT_START += '，；：）'

def text(v):
    """Chinese text, escaped."""
    v = v.get('zh', v.get('en', '')) if isinstance(v, dict) else str(v)
    return escape(v).replace('–', '-')

def link(url, label):
    return f'<link href="{url}">{label}</link>'

def build(pages):
    one = pages == 1
    size = 9.2 if one else 10
    normal = ParagraphStyle('body', fontName='Chinese', fontSize=size, leading=size * (1.19 if one else 1.32),
                            spaceAfter=1 if one else 3, wordWrap='CJK')
    title = ParagraphStyle('name', parent=normal, fontSize=19, leading=24)
    section = ParagraphStyle('section', parent=normal, fontSize=size + 1.8, leading=(size + 1.8) * 1.25,
                             spaceBefore=4 if one else 9, spaceAfter=0, keepWithNext=True)
    heading = ParagraphStyle('heading', parent=normal, spaceBefore=1.5 if one else 4, keepWithNext=True)
    bullet = ParagraphStyle('bullet', parent=normal, leftIndent=11, bulletIndent=1)
    story = []
    def p(s, style=normal):
        story.append(Paragraph(s, style))
    def sec(s):
        p(s, section)
        rule = HRFlowable(width='100%', thickness=0.8, color=colors.black, spaceBefore=1, spaceAfter=3)
        rule.keepWithNext = True
        story.append(rule)
    def bullets(items):
        for s in items:
            if one and isinstance(s, dict) and s.get('two_page_only'):
                continue
            story.append(Paragraph(text(s), bullet, bulletText='•'))
    def job(e):
        p(f"{text(e['role'])}，{text(e['organization'])} | {text(e['period'])}", heading)
        bullets(e.get('details') or [])
    profile = DATA['profile']['zh']
    email, linkedin = profile['email'][0], profile['links']['linkedin']
    p(text(profile['name']), title)
    p(' | '.join([link('mailto:' + email, email), '+1 (612) 456-3527',
                  link(profile['links']['website'], 'hbbbba.github.io/Resume'),
                  link(linkedin, linkedin.split('www.')[-1])]))
    p('南加州大学博士生，现居洛杉矶，预计 2028 年 5 月毕业。可在 2027 年 5 月至 8 月实习。')
    if one:
        p(text(profile['intro'][1]))
    else:
        sec('研究方向')
        p(text(profile['intro'][1]))
    sec('教育经历')
    for index in [0, 2, 4]:
        e = DATA['education'][index]
        p(f"{text(e['institution'])}，{text(e['degree'])} | {text(e['period'])}")
        if index == 0:
            p('导师：钱风教授。2022 年在明尼苏达大学开始读博，后随导师转至南加州大学。')
    sec('经历' if one else '研究经历')
    job(DATA['experience'][0])
    for item in DATA['research']:
        side = [link(x['url'], text(x['label'])) for x in item.get('papers', [])]
        side += [text(item[k]) for k in ('role', 'note') if item.get(k)]
        p(' | '.join([text(item['title'])] + (['，'.join(side)] if side else [])), heading)
        bullets(item['details'])
    for e in DATA['experience'][1:]:
        job(e)
    if not one:
        bullets([DATA['wireless_note']])
    if one:
        e = DATA['industry_experience'][0]
        p(f"{text(e['role'])}，{text(e['organization'])}，用 C++ 开发辅助驾驶软件 | {text(e['period'])}", heading)
    else:
        sec('论文')
        for number, pub in enumerate(DATA['publications'], 1):
            url = pub.get('url') or 'https://doi.org/' + pub['doi']
            note = '，' + text(pub['note']) if pub.get('note') else ''
            p(f"{number}. {', '.join(pub['authors'])}. {link(url, text(pub['title']))}. "
              f"{text(pub['venue'])}, {pub['year']}{note}")
    sec('技能')
    for s in DATA['skills']:
        p(f"{text(s['label'])}：{text(s['items'])}")
    if one:
        sec('论文、教学与奖项')
        p('共七篇。HotMobile 2026、INFOCOM 2026（海报）和 ICNP 2020 为第一作者，NSDI 2024 为合作者。完整列表见'
          + link(profile['links']['website'], '个人主页') + '。')
        p('；'.join(text(x) for x in DATA['teaching'] + [DATA['honors_awards'][i] for i in (0, 2)]) + '。')
    else:
        sec('实习、教学与奖项')
        job(DATA['industry_experience'][0])
        p('；'.join(text(x) for x in DATA['teaching'] + DATA['honors_awards'][:3]) + '。')
    out = ROOT / 'site' / f'cv_zh_{pages}page.pdf'
    doc = SimpleDocTemplate(str(out), pagesize=letter, rightMargin=44, leftMargin=44,
                            topMargin=32 if one else 46, bottomMargin=30 if one else 44, title=f'{profile["name"]} - {pages}-page resume',
                            author='Bin Hu')
    doc.build(story)
    actual = len(PdfReader(out).pages)
    if actual != pages:
        raise ValueError(f'{out.name}: expected {pages} pages, got {actual}; edit content or spacing.')
    print(f'{out}: {actual} page(s)')

if __name__ == '__main__':
    (ROOT / 'site').mkdir(exist_ok=True)
    for count in [1, 2]:
        build(count)
