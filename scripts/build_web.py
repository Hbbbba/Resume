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
        "projects": "Projects",
        "publications": "Publications",
        "experience": "Experience",
        "education": "Education",
        "skills": "Skills",
        "teaching_honors": "Teaching and honors",
        "advisor": "Advisor",
        "colon": ": ",
        "list_sep": ", ",
        # The English 1- and 2-page files are finished PDFs kept in site/.
        "pdfs": [("cv_en_1page.pdf", "Software resume (1 page)"),
                 ("cv_en_2page.pdf", "Research resume (2 pages)")],
        "full_cv": ("cv_en.pdf", "Full CV (PDF)"),
    },
    "zh": {
        "projects": "项目",
        "publications": "论文",
        "experience": "经历",
        "education": "教育背景",
        "skills": "技能",
        "teaching_honors": "教学与荣誉",
        "advisor": "导师",
        "colon": "：",
        "list_sep": "，",
        "pdfs": [("cv_zh_1page.pdf", "软件方向简历（1 页）"),
                 ("cv_zh_2page.pdf", "研究方向简历（2 页）")],
        "full_cv": ("cv_zh.pdf", "完整简历（PDF）"),
    },
}


def h(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def pick(v, lang: str):
    if isinstance(v, dict):
        return v.get(lang, v.get("en", ""))
    return "" if v is None else v


def rich(v, lang: str) -> str:
    """Escape text and turn **marked** parts into bold."""
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", h(pick(v, lang)))


def link(url: str, text: str, cls: str = "") -> str:
    attr = f' class="{cls}"' if cls else ""
    return f'<a{attr} href="{h(url)}">{h(text)}</a>'


def section(key: str, lang: str, body: str) -> str:
    return f'<section class="section">\n<h2>{h(I18N[lang][key])}</h2>\n{body}\n</section>'


def bullets(items: list, lang: str) -> str:
    return "<ul>" + "".join(f"<li>{rich(x, lang)}</li>" for x in items) + "</ul>" if items else ""


def item(title: str, right: str, body: str) -> str:
    return (f'<div class="item"><div class="row"><h3>{title}</h3>'
            f'<div class="side">{right}</div></div>\n{body}</div>')


def build_header(profile: dict, lang: str) -> str:
    t = I18N[lang]
    name = h(profile["name"])
    email = profile["email"][0]
    buttons = [link(f, label, "button primary") for f, label in t["pdfs"]]
    buttons.append(link(profile["links"]["linkedin"], "LinkedIn", "button"))
    buttons.append(link(f"mailto:{email}", email, "button"))
    bio = "".join(f"<p>{rich(x, lang)}</p>" for x in profile["bio"])
    return f"""<header class="header">
<img class="photo" src="{h(profile['photo'])}" alt="{name}" width="800" height="1158">
<div class="intro">
<h1>{name}</h1>
<p class="tagline">{h(profile['tagline'])}<span class="place"> · {h(profile['location'])}</span></p>
<p class="seeking">{h(profile['seeking'])}</p>
{bio}
<div class="buttons">{"".join(buttons)}</div>
<p class="more">{link(*t['full_cv'])}</p>
</div>
</header>"""


def build_projects(items: list, lang: str) -> str:
    out = []
    for p in items:
        right = h(pick(p.get("role"), lang))
        if p.get("url"):
            right += (h(I18N[lang]["list_sep"]) if right else "") + link(p["url"], pick(p["paper"], lang))
        out.append(item(h(pick(p["title"], lang)), right, bullets(p["details"], lang)))
    return section("projects", lang, "\n".join(out))


def build_publications(items: list, lang: str) -> str:
    out = []
    for p in items:
        url = p.get("url") or ("https://doi.org/" + p["doi"] if p.get("doi") else "")
        title = link(url, p["title"]) if url else h(p["title"])
        authors = ", ".join(f"<strong>{h(a)}</strong>" if a == "Bin Hu" else h(a) for a in p["authors"])
        venue = f"{h(p['venue'])}, {h(p['year'])}"
        if p.get("note"):
            venue += h(I18N[lang]["list_sep"]) + h(pick(p["note"], lang))
        out.append(f'<li><div class="pub">{title}</div><div class="small">{authors}</div>'
                   f'<div class="small">{venue}</div></li>')
    return section("publications", lang, "<ol>" + "\n".join(out) + "</ol>")


def build_experience(items: list, lang: str) -> str:
    out = []
    for e in items:
        title = f'{h(pick(e["role"], lang))}<span class="org">{h(I18N[lang]["list_sep"])}{h(pick(e["organization"], lang))}</span>'
        out.append(item(title, h(pick(e["period"], lang)), bullets(e.get("details") or [], lang)))
    return section("experience", lang, "\n".join(out))


def build_education(items: list, lang: str) -> str:
    t = I18N[lang]
    out = []
    for e in items:
        sub = h(pick(e["degree"], lang))
        if e.get("advisor"):
            sub += f' · {h(t["advisor"])}{t["colon"]}{h(pick(e["advisor"], lang))}'
        out.append(item(h(pick(e["institution"], lang)), h(pick(e["period"], lang)), f'<div class="small">{sub}</div>'))
    return section("education", lang, "\n".join(out))


def build_skills(items: list, lang: str) -> str:
    colon = I18N[lang]["colon"]
    return section("skills", lang, "\n".join(
        f'<p class="skill"><strong>{h(pick(s["label"], lang))}{colon}</strong>{h(pick(s["items"], lang))}</p>'
        for s in items))


def build_page(data: dict, lang: str) -> str:
    return "\n".join([
        build_header(data["profile"][lang], lang),
        build_projects(data["projects"], lang),
        build_publications(data["publications"], lang),
        build_experience(data["experience"] + data["industry_experience"], lang),
        build_education(data["education"], lang),
        build_skills(data["skills"], lang),
        section("teaching_honors", lang, bullets(data["teaching"] + data["honors_awards"], lang)),
    ])


def main() -> None:
    data = yaml.safe_load(CONTENT.read_text(encoding="utf-8"))
    css = STYLE_CSS.read_text(encoding="utf-8")
    en, zh = data["profile"]["en"], data["profile"]["zh"]
    site = en["links"]["website"]
    titles = json.dumps({"en": en["page_title"], "zh": zh["page_title"]}, ensure_ascii=False)

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{h(en['page_title'])}</title>
<meta name="description" content="{h(en['description'])}">
<link rel="canonical" href="{h(site)}">
<meta property="og:type" content="profile">
<meta property="og:title" content="{h(en['page_title'])}">
<meta property="og:description" content="{h(en['description'])}">
<meta property="og:url" content="{h(site)}">
<meta property="og:image" content="{h(site + en['photo'])}">
<meta property="og:image:alt" content="{h(en['name'])}">
<meta property="og:locale" content="en_US">
<meta property="og:locale:alternate" content="zh_CN">
<meta name="twitter:card" content="summary">
<style>
{css}</style>
</head>
<body>
<div class="container">
<div class="lang-switch" id="lang-switch" hidden>
<button type="button" data-lang="en" aria-pressed="true">EN</button>
<button type="button" data-lang="zh" lang="zh-CN" aria-pressed="false">中文</button>
</div>
<main id="page-en" lang="en">
{build_page(data, "en")}
</main>
<main id="page-zh" lang="zh-CN" hidden>
{build_page(data, "zh")}
</main>
</div>
<script>
(function () {{
  var titles = {titles};
  var bar = document.getElementById("lang-switch");
  var buttons = bar.querySelectorAll("button");
  function setLanguage(lang) {{
    if (!titles[lang]) lang = "en";
    document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
    document.title = titles[lang];
    document.getElementById("page-en").hidden = lang !== "en";
    document.getElementById("page-zh").hidden = lang !== "zh";
    buttons.forEach(function (b) {{ b.setAttribute("aria-pressed", String(b.dataset.lang === lang)); }});
  }}
  buttons.forEach(function (b) {{
    b.addEventListener("click", function () {{
      setLanguage(b.dataset.lang);
      try {{ localStorage.setItem("language", b.dataset.lang); }} catch (e) {{}}
    }});
  }});
  var saved = "en";
  try {{ saved = localStorage.getItem("language") || "en"; }} catch (e) {{}}
  setLanguage(saved);
  bar.hidden = false;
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
