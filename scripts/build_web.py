#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build site/index.html from content.yml. Both languages are static HTML; English shows without JavaScript."""

from __future__ import annotations
from pathlib import Path
import html
import json
import re
import sys

try:
    import yaml  # type: ignore
except Exception:
    print("Missing dependency: PyYAML. Install with: pip install pyyaml", file=sys.stderr)
    raise

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content.yml"
STYLE_CSS = ROOT / "assets" / "style.css"
OUT_HTML = ROOT / "site" / "index.html"

I18N = {
    "en": {
        "lang": "en",
        "menu": "Resume and CV",
        # The English 1- and 2-page files are finished PDFs kept in site/.
        "pdfs": [("cv_en_1page.pdf", "Software resume (PDF), 1 page"),
                 ("cv_en_2page.pdf", "Research resume (PDF), 2 pages"),
                 ("cv_en.pdf", "Full CV (PDF)")],
        "research": "Research",
        "publications": "Publications",
        "timeline": "Education and experience",
        "teaching": "Teaching and awards",
        "nav": [("research", "Research"), ("publications", "Publications"), ("timeline", "Experience")],
        "nav_label": "Sections",
        "works_on": "Works on",
        "more": "More",
        "sep": ", ",
        "semicolon": "; ",
    },
    "zh": {
        "lang": "zh-CN",
        "menu": "简历",
        "pdfs": [("cv_zh_1page.pdf", "软件方向简历（PDF），1 页"),
                 ("cv_zh_2page.pdf", "研究方向简历（PDF），2 页"),
                 ("cv_zh.pdf", "完整简历（PDF）")],
        "research": "研究",
        "publications": "论文",
        "timeline": "教育与经历",
        "teaching": "教学与奖项",
        "nav": [("research", "研究"), ("publications", "论文"), ("timeline", "经历")],
        "nav_label": "栏目",
        "works_on": "研究方向",
        "more": "详细",
        "sep": "、",
        "semicolon": "；",
    },
}


# Phrases that must not be split at the end of a line.
KEEP = {
    "en": re.compile(r"Ph\.D\. student|Feng Qian|Raspberry Pi|Jetson Nano|USRP B210|MATLAB and C\+\+|EE 250"
                     r"|a radio modulator|Summer 2027|May to August|Graduating May 2028|up to 20%|30% to 66%"
                     r"|\d[\d,.]*\+? (?:Mbps|km|seconds|minutes|tests|traces|video streams)"
                     r"|\w+(?:-\w+)+"),  # words with a hyphen
    "zh": re.compile(r"Raspberry Pi|Jetson Nano|USRP B210|MATLAB 和 C\+\+|EE 250|30% 到 66%|最多提高 20%|NN-Defined|T-Mobile"
                     r"|吞吐量|(?:(?:接通)?星链)?链路|拥塞控制|数据包|接收端|接收机|商用芯片|核心网|缓冲区|方法|已发表|SIGCOMM 2025|完成|随机初始化|视频通话|冲突信号|仿真|二等奖|南加州大学|实习|研发计划|此前我研究无线通信，|主要是 LoRa。"
                     r"|[45]G(?:/5G)?|\d[\d,.]* ?(?:Mbps|%|公里|分钟|次|秒|条|万|倍|个|年|月)"),
}


def h(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def pick(v, lang: str):
    if isinstance(v, dict):
        return v.get(lang, v.get("en", ""))
    return "" if v is None else v


def prose(s, lang: str) -> str:
    """Escaped text with the KEEP phrases and the last few words held together."""
    keep = [m.span() for m in KEEP[lang].finditer(s)]
    # The end of a paragraph: about a fifth of a line, so that no line holds one short word.
    tail = max(s.rfind(" ", 0, len(s) - 17), 0) if lang == "en" else len(s) - 8
    if tail > 0:
        if lang == "zh":  # do not start inside a Latin word or number, or at a punctuation mark
            while re.match(r"[ -~][ -~]|[，。；：、）]", s[tail - 1:tail + 1]) or s[tail] in "，。；：、） ":
                tail -= 1
        else:
            tail += 1
        tail = min([a for a, z in keep if z > tail] + [tail])
        keep = [(a, z) for a, z in keep if z <= tail] + [(tail, len(s))]
    out, end = [], 0
    for a, z in keep:
        out += [h(s[end:a]), f'<span class="keep">{h(s[a:z])}</span>']
        end = z
    text = "".join(out) + h(s[end:])
    # This sentence starts a new line if it does not fit, and breaks inside only on a very narrow screen.
    return re.sub(r'<span class="keep">此前我.*</span>', r'<span style="display:inline-block">\g<0></span>', text)


def build_authors(names: list) -> str:
    """No break inside a name, and the last two names stay together."""
    names = [f"<strong>{h(a)}</strong>" if a == "Bin Hu" else h(a) for a in names]
    parts = names[:-2] + [", ".join(names[-2:])]
    return ", ".join(f'<span class="keep">{x}</span>' for x in parts)


def link(url: str, text: str) -> str:
    return f'<a href="{h(url)}">{h(text)}</a>'


def section(key: str, lang: str, body: str) -> str:
    return f'<section id="{lang}-{key}">\n<h2>{h(I18N[lang][key])}</h2>\n{body}\n</section>'


def build_tools(lang: str) -> str:
    """Language switch and the three-dot menu."""
    t = I18N[lang]
    items = "\n".join(f"<li>{link(f, label)}</li>" for f, label in t["pdfs"])
    if lang == "en":
        switch = '<span aria-current="true">English</span><a href="#zh" lang="zh-CN">中文</a>'
    else:
        switch = '<a href="#en" lang="en">English</a><span aria-current="true">中文</span>'
    return f"""<div class="tools">
<div class="switch">{switch}</div>
<details class="menu">
<summary aria-label="{h(t['menu'])}" title="{h(t['menu'])}">⋮</summary>
<ul>
{items}
</ul>
</details>
</div>"""


def build_side(profile: dict, lang: str) -> str:
    t = I18N[lang]
    email = profile["email"][0]
    position = "\n".join(f"<p>{h(x)}</p>" for x in profile["position"].split(", "))
    seeking = prose(profile["seeking"], lang)
    if lang == "zh":  # break lines only after punctuation
        seeking = h(profile["seeking"]).replace(" ", "&nbsp;")
    works_on = "\n".join(f"<li>{h(x)}</li>" for x in profile["works_on"])
    return f"""<header class="side">
<div class="side-inner">
<img class="portrait" src="{h(profile['photo'])}" alt="{h(profile['name'])}" width="800" height="1158">
<div class="who">
<h1>{h(profile['name'])}</h1>
{position}
<p>{h(profile['city'])}</p>
<p class="contact">{link("mailto:" + email, email)}</p>
<p>{link(profile['links']['linkedin'], "LinkedIn")}</p>
</div>
<div class="works-on">
<h2>{h(t['works_on'])}</h2>
<ul>
{works_on}
</ul>
</div>
<p class="seeking">{seeking}</p>
</div>
</header>"""


def build_nav(lang: str) -> str:
    t = I18N[lang]
    links = "\n".join(link(f"#{lang}-{key}", label) for key, label in t["nav"])
    return f'<nav aria-label="{h(t["nav_label"])}">\n{links}\n</nav>'


def build_venue(item: dict, lang: str) -> str:
    """One line per part in the label column; the separators show on phones, where the parts share a line."""
    parts = []
    for p in item.get("papers", []):
        part = f'<span class="part">{link(p["url"], pick(p["label"], lang))}</span>'
        parts.append(part)
    separator = f'<span class="sep">{I18N[lang]["semicolon"]}</span>'
    return separator.join(parts) or h(pick(item.get("note"), lang))


def build_projects(items: list, lang: str) -> str:
    t = I18N[lang]
    out = []
    for r in items:
        title = pick(r["title"], lang)
        text = f'<p>{prose(pick(r["text"], lang), lang)}</p>'
        tools = h(t["sep"].join(r.get("tools", [])))
        block = [f"<h3>{prose(title, lang)}</h3>"]
        if r.get("summary"):
            block.append(f'<p class="summary">{prose(pick(r["summary"], lang), lang)}</p>')
            if r.get("result"):
                block.append(f'<p class="result">{prose(pick(r["result"], lang), lang)}</p>')
            if tools:
                block.append(f'<p class="small used">{tools}</p>')
            block.append(f'<details class="more">\n<summary aria-label="{h(t["more"])}: {h(title)}">{h(t["more"])}</summary>\n'
                         f"{text}\n</details>")
        else:
            block.append(text)
            if tools:
                block.append(f'<p class="small tools-only">{tools}</p>')
        venue = build_venue(r, lang)
        label = f'<p class="label venue">{venue}</p>\n' if venue else ""
        out.append(f'<article class="row">\n{label}<div class="body">\n' + "\n".join(block) + "\n</div>\n</article>")
    return "\n".join(out)


def build_publications(items: list, lang: str) -> str:
    out = []
    for p in items:
        url = p.get("url") or "https://doi.org/" + p["doi"]
        venue = h(p["venue"])
        if p.get("note"):
            venue += " · " + h(pick(p["note"], lang))
        out.append(f'<li class="row"><p class="label">{h(p["year"])}</p>\n<div class="body">'
                   f'<h3><a href="{h(url)}">{prose(p["title"], "en")}</a></h3>'
                   f'<p class="authors">{build_authors(p["authors"])}</p><p class="small">{venue}</p></div></li>')
    return '<ul class="pubs">\n' + "\n".join(out) + "\n</ul>"


def build_timeline(items: list, lang: str) -> str:
    rows = "\n".join(f'<li class="row"><p class="label">{h(pick(x["date"], lang))}</p> <p class="body">{prose(x[lang], lang)}</p></li>' for x in items)
    return f'<ul class="timeline">\n{rows}\n</ul>'


def build_page(data: dict, lang: str) -> str:
    profile = data["profile"][lang]
    # "Other software", the last research item, comes after the wireless projects.
    projects = data["research"][:-1] + data["wireless"] + data["research"][-1:]
    teaching = "\n".join(f'<li class="row"><p class="body">{prose(pick(x, lang), lang)}</p></li>' for x in data["teaching"] + data["honors_awards"][:3])
    return "\n\n".join([
        f'<main id="{lang}" lang="{I18N[lang]["lang"]}">',
        build_tools(lang),
        build_side(profile, lang),
        build_nav(lang),
        '<div class="content">',
        '<div class="row intro">\n<div class="body">\n' + "\n".join(f"<p>{prose(x, lang)}</p>" for x in profile["intro"]) + "\n</div>\n</div>",
        section("research", lang, build_projects(projects, lang)
                + f'\n<div class="row"><p class="body">{prose(data["wireless_note"][lang], lang)}</p></div>'),
        section("publications", lang, build_publications(data["publications"], lang)),
        section("timeline", lang, build_timeline(data["timeline"], lang)),
        section("teaching", lang, f'<ul class="timeline">\n{teaching}\n</ul>'),
        "</div>",
        "</main>",
    ])


def main() -> None:
    data = yaml.safe_load(CONTENT.read_text(encoding="utf-8"))
    css = STYLE_CSS.read_text(encoding="utf-8")
    en, zh = data["profile"]["en"], data["profile"]["zh"]
    site = en["links"]["website"]
    description = en["intro"][0]
    titles = json.dumps({"en": en["page_title"], "zh": zh["page_title"]}, ensure_ascii=False)

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{h(en['page_title'])}</title>
<meta name="description" content="{h(description)}">
<link rel="canonical" href="{h(site)}">
<meta property="og:type" content="profile">
<meta property="og:title" content="{h(en['page_title'])}">
<meta property="og:description" content="{h(description)}">
<meta property="og:url" content="{h(site)}">
<meta property="og:image" content="{h(site + en['photo'])}">
<style>
{css}</style>
</head>
<body>
{build_page(data, "en")}

{build_page(data, "zh")}

<script>
// The language switch and the menu work without this script.
// It keeps the chosen language, sets the title, closes the menu,
// and opens the details for printing in browsers where the style sheet cannot.
(function () {{
  var titles = {titles};
  function update() {{
    var lang = /^#zh/.test(location.hash) ? "zh" : "en";
    document.title = titles[lang];
    document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
    try {{ if (location.hash) localStorage.setItem("language", lang); }} catch (e) {{}}
  }}
  try {{ if (!location.hash && localStorage.getItem("language") === "zh") location.replace("#zh"); }} catch (e) {{}}
  update();
  window.addEventListener("hashchange", update);

  document.addEventListener("click", function (e) {{
    document.querySelectorAll(".menu[open]").forEach(function (m) {{ if (!m.contains(e.target)) m.open = false; }});
  }});
  document.addEventListener("keydown", function (e) {{
    if (e.key !== "Escape") return;
    document.querySelectorAll(".menu[open]").forEach(function (m) {{ m.open = false; m.querySelector("summary").focus(); }});
  }});

  var opened = [];
  window.addEventListener("beforeprint", function () {{
    opened = Array.from(document.querySelectorAll(".more:not([open])"));
    opened.forEach(function (d) {{ d.open = true; }});
  }});
  window.addEventListener("afterprint", function () {{
    opened.forEach(function (d) {{ d.open = false; }});
  }});
}})();
</script>
</body>
</html>
"""
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html_doc, encoding="utf-8")
    print(f"Wrote {OUT_HTML}")


if __name__ == "__main__":
    main()
