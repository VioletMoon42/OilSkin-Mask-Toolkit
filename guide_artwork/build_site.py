"""Build the OilSkin quick guide from the toolkit's own documents and pictures.

    python build_site.py --toolkit <toolkit folder> --output <folder>

Writes <output>/site (index.html and img/, for a web host such as Cloudflare Pages)
and <output>/OilSkin_Quick_Start.html (one file with the pictures inside, for offline use).
Needs: pip install markdown Pillow
"""
import argparse
import json
import posixpath
import re
import shutil
from base64 import b64encode
from html import escape, unescape
from pathlib import Path

import markdown
from PIL import Image

from site_text import TEXT

HERE = Path(__file__).resolve().parent
LANG_OF = {"KO": "ko", "EN": "en", "ZH-CN": "zh"}
DOC_PAGES = {"Details": "details", "Skin_Normal": "normal", "Guide": "commands"}


def inline(text):
    """**bold**, `code` and [text](https://link) in the short guide copy."""
    text = escape(text, quote=False)
    text = re.sub(r"\[([^\]]+)\]\((https://[^)\s]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", text)


class Site:
    def __init__(self, toolkit):
        self.toolkit = toolkit
        self.version = re.search(r'__version__ = "([\d.]+)"', (toolkit / "Source/oilskin_i18n.py").read_text("utf-8"))[1]
        self.short = ".".join(self.version.split(".")[:2])
        self.images = {}   # key -> (source path, width, height)
        self.pages = {}    # (lang, page) -> (title, html)

    def fill(self, text):
        return text.replace("{v}", self.short).replace("{full}", self.version)

    # ----- pictures -----
    def image(self, relative):
        """Register a picture of the toolkit and return its key, width and height."""
        relative = posixpath.normpath(relative)
        guide = re.fullmatch(r"Docs/Guide/(Controls/)?(KO|EN|ZH-CN)/(.*\.png)", relative)
        if guide:
            key = f"{LANG_OF[guide[2]]}/{'controls/' if guide[1] else ''}{guide[3]}"
        else:
            key = "example/" + posixpath.basename(relative)
        if key not in self.images:
            source = self.toolkit / relative
            with Image.open(source) as picture:
                self.images[key] = (source, *picture.size)
        return key, self.images[key][1], self.images[key][2]

    # ----- the designed quick guide -----
    def figures(self, lang, t, section):
        out = []
        for index, (name, caption) in enumerate(section.get("figs", ())):
            key, w, h = self.image(f"Docs/Guide/{t['folder']}/{name}.png")
            if index == 0:
                out.append(f'<figure class="shot"><button type="button" class="peek" data-view="{key}" data-alt="{escape(caption)}">'
                           f'<img data-img="{key}" width="{w}" height="{h}" alt="{escape(caption)}">'
                           f'<span class="cue">{escape(t["view"])}</span></button></figure>')
            else:
                if index == 1:
                    out.append('<p class="pics">')
                out.append(f'<button type="button" class="pic" data-view="{key}" data-alt="{escape(caption)}">{escape(caption)}</button>')
        if len(section.get("figs", ())) > 1:
            out.append("</p>")
        return "".join(out)

    def section(self, lang, t, s, level):
        number = f'<span class="num">{s["num"]}</span>' if "num" in s else ""
        out = [f'<section class="part{" step" if number else ""}" id="{lang}-{s["id"]}">',
               f'<h{level}>{number}{escape(self.fill(s["title"]))}</h{level}>']
        if "lead" in s:
            out.append(f'<p class="lead">{inline(s["lead"])}</p>')
        if "steps" in s:
            out.append("<ol>" + "".join(f"<li>{inline(self.fill(x))}</li>" for x in s["steps"]) + "</ol>")
        if "code" in s:
            out.append(f"<pre><code>{escape(s['code'])}</code></pre>")
        if "after" in s:
            out.append(f"<p>{inline(s['after'])}</p>")
        if "note" in s:
            out.append(f'<p class="note">{inline(s["note"])}</p>')
        out.append(self.figures(lang, t, s))
        if "link" in s:
            page, label = s["link"]
            out.append(f'<p class="next"><a href="#{lang}/{page}">{escape(label)}</a></p>')
        out.append("</section>")
        return "".join(out)

    def home(self, lang, t):
        nav = [f'<nav class="rail" aria-label="{escape(t["rail"])}"><ul>']
        flow = []
        grouped = False
        for s in t["sections"]:
            if "num" in s and not grouped:
                grouped = True
                nav.append(f'<li class="grp">{escape(t["group"])}</li>')
                flow.append(f'<h2 class="group">{escape(t["group"])}</h2>')
            number = f'<span class="n">{s["num"]}</span>' if "num" in s else ""
            nav.append(f'<li{" class=sub" if number else ""}><a href="#{lang}/home/{s["id"]}">{number}{escape(s["nav"])}</a></li>')
            flow.append(self.section(lang, t, s, 3 if "num" in s else 2))
        for block in (t["help"], t["more"]):
            nav.append(f'<li><a href="#{lang}/home/{block["id"]}">{escape(block["nav"])}</a></li>')
        nav.append("</ul></nav>")
        h = t["help"]
        flow.append(f'<section class="part" id="{lang}-{h["id"]}"><h2>{escape(h["title"])}</h2><dl class="faq">'
                    + "".join(f"<dt>{escape(q)}</dt><dd>{inline(a)}</dd>" for q, a in h["items"]) + "</dl></section>")
        m = t["more"]
        flow.append(f'<section class="part" id="{lang}-{m["id"]}"><h2>{escape(m["title"])}</h2><ul class="docs">'
                    + "".join(f'<li><a href="#{lang}/{page}">{escape(self.fill(label))}</a><span>{escape(note)}</span></li>'
                              for page, label, note in m["items"]) + "</ul></section>")
        a, b, c = (escape(x) for x in t["demo"])
        routes = "".join(f'<li><a href="#{lang}/home/{anchor}"><b>{escape(title)}</b><span>{escape(note)}</span></a></li>'
                         for anchor, title, note in t["routes"])
        hero = (f'<section class="hero"><div class="in"><div class="say"><h1>{escape(t["h1"])}</h1><p>{escape(t["lead"])}</p></div>'
                f'<div class="demo" role="img" aria-label="{escape(t["demo_alt"])}">{DEMO}'
                f'<ol aria-hidden="true"><li>{a}</li><li>{b}</li><li>{c}</li></ol></div></div>'
                f'<div class="in"><h2 class="ask">{escape(t["pick"])}</h2><ul class="routes">{routes}</ul></div></section>')
        return (hero + '<div class="guide">' + "".join(nav) + '<div class="flow">' + "".join(flow)
                + f'<p class="foot">{escape(t["foot"])}</p></div></div>')

    # ----- the toolkit's documents -----
    def route(self, lang, target):
        """Where a link to another toolkit document goes on the site."""
        name = posixpath.basename(target)
        readme = re.fullmatch(r"README_(KO|EN|ZH-CN)\.md", name)
        if readme:
            return f"#{LANG_OF[readme[1]]}"
        doc = re.fullmatch(r"(\w+?)_(KO|EN|ZH-CN)\.md", name)
        if doc and doc[1] in DOC_PAGES:
            return f"#{LANG_OF[doc[2]]}/{DOC_PAGES[doc[1]]}"
        if name == "CHANGELOG.md":
            return f"#{lang}/changes"
        if name == "RQMT.md":
            return f"#{lang}/home/start"
        if name.endswith(".txt"):
            return f"#{lang}/copy"
        return None

    def document(self, lang, relative, text):
        folder = posixpath.dirname(relative)
        text = re.sub(r"^\[[^\]]+\]\(README_[A-Z-]+\.md\) · \[[^\]]+\]\(README_[A-Z-]+\.md\)\s*$", "", text, flags=re.M)
        text = re.sub(r"^\[[^\]]+\]\(\.\./README_[A-Z-]+\.md\)\s*$", "", text, flags=re.M)   # the page has its own way back
        html = markdown.markdown(text, extensions=["tables", "fenced_code"])

        def picture(match):
            attrs = dict(re.findall(r'(\w+)="([^"]*)"', match[1]))
            key, w, h = self.image(posixpath.join(folder, unescape(attrs["src"])))
            alt = attrs.get("alt", "")
            return (f'<figure><button type="button" class="strip" data-view="{key}" data-alt="{alt}">'
                    f'<img data-img="{key}" width="{w}" height="{h}" alt="{alt}"></button></figure>')
        html = re.sub(r"<p><img ([^>]+?)/?></p>", picture, html)
        assert "<img " not in html.replace("<img data-img", ""), relative

        def link(match):
            href, label = unescape(match[1]), match[2]
            if re.match(r"https?://", href):
                return f'<a href="{escape(href)}" target="_blank" rel="noopener">{label}</a>'
            target = posixpath.normpath(posixpath.join(folder, href))
            assert (self.toolkit / target).exists(), (relative, href)
            if target.endswith(".png"):
                key, _, _ = self.image(target)
                return f'<button type="button" class="pic" data-view="{key}" data-alt="{escape(re.sub("<[^>]+>", "", label))}">{label}</button>'
            route = self.route(lang, target)
            if route:
                return f'<a href="{route}">{label}</a>'
            return f'{label} <code class="path">{escape(target)}</code>'
        html = re.sub(r'<a href="([^"]+)">(.*?)</a>', link, html, flags=re.S)
        html = html.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
        title = re.sub("<[^>]+>", "", re.search(r"<h1>(.*?)</h1>", html, re.S)[1])
        return unescape(title), html

    def read(self, relative):
        return (self.toolkit / relative).read_text("utf-8-sig").replace("\r\n", "\n")

    def changes(self, t):
        log = self.read("CHANGELOG.md")
        out = [f"# {t['changes_title']}\n"]
        for release in re.split(r"^(?=## )", log, flags=re.M)[1:]:
            heading, body = release.split("\n", 1)
            part = re.search(rf"^### {re.escape(t['changes_part'])}\n(.*?)(?=^### |\Z)", body, re.M | re.S)
            if part:
                out.append(f"{heading}\n{part[1]}")
        return "\n".join(out)

    def build(self):
        for lang, t in TEXT.items():
            f = t["folder"]
            self.pages[lang, "home"] = (self.fill(t["title"]), self.home(lang, t))
            for name, page in DOC_PAGES.items():
                relative = f"Docs/{name}_{f}.md"
                if (self.toolkit / relative).exists():
                    self.pages[lang, page] = self.document(lang, relative, self.read(relative))
            self.pages[lang, "changes"] = self.document(lang, "CHANGELOG.md", self.changes(t))
        heading, body = self.read("모드에_직접_적용하기.txt").split("\n", 1)
        linked = {lang for _, html in self.pages.values() for lang in re.findall(r'href="#(\w+)/copy"', html)}
        for lang in linked:
            self.pages[lang, "copy"] = (heading.strip(), f"<h1>{escape(heading.strip())}</h1><pre>{escape(body.strip(chr(10)))}</pre>")
        # every in-site link must lead to something that exists
        for (lang, page), (_, html) in self.pages.items():
            for target in re.findall(r'<a href="#([^"]+)"', html):
                parts = target.split("/")
                where = (parts[0], parts[1] if len(parts) > 1 else "home")
                assert where in self.pages, (lang, page, target)
                if len(parts) > 2:
                    assert f'id="{parts[0]}-{parts[2]}"' in self.pages[where][1], (lang, page, target)
            for key in re.findall(r'data-(?:img|view)="([^"]+)"', html):
                assert key in self.images, key

    def html(self, inline_images):
        strings = {lang: {"lang": t["html_lang"], "tag": self.fill(t["tag"]), "close": t["close"]} for lang, t in TEXT.items()}
        body = []
        for (lang, page), (title, html) in self.pages.items():
            t = TEXT[lang]
            if page != "home":
                html = f'<p class="back"><a href="#{lang}">{escape(t["back"])}</a></p><article>{html}</article>'
            body.append(f'<main class="page {"home" if page == "home" else "doc"}" data-lang="{lang}" data-page="{page}" '
                        f'data-title="{escape(title)}" lang="{t["html_lang"]}" hidden>{html}</main>')
        langs = "".join(f'<button type="button" data-lang="{lang}" lang="{t["html_lang"]}">{t["name"]}</button>' for lang, t in TEXT.items())
        noscript = "<br>".join(escape(t["noscript"]) for t in TEXT.values())
        if inline_images:
            data = {key: "data:image/png;base64," + b64encode(source.read_bytes()).decode() for key, (source, _, _) in sorted(self.images.items())}
            images = json.dumps(data)
        else:
            images = "null"
        first = TEXT["ko"]
        page = (HERE / "site_template.html").read_text("utf-8")
        for mark, value in (("{{TITLE}}", escape(self.fill(first["title"]))), ("{{DESCRIPTION}}", escape(first["lead"])),
                            ("{{LANGS}}", langs), ("{{NOSCRIPT}}", noscript), ("{{PAGES}}", "".join(body)),
                            ("{{STRINGS}}", json.dumps(strings, ensure_ascii=False)), ("{{IMAGES}}", images)):
            assert page.count(mark) == 1, mark
            page = page.replace(mark, value)
        assert "{{" not in page
        return page


DEMO = """<svg viewBox="0 0 620 150" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false">
<g transform="translate(0 15)" clip-path="url(#pane)"><rect width="180" height="120" fill="#33443c"/>
<use href="#arm" fill="#e7b596"/><rect x="92" y="68" width="120" height="14" fill="#c98f74" opacity=".55" clip-path="url(#skin)"/>
<use href="#glove" fill="#1b2230"/><rect x="74" y="32" width="18" height="58" rx="5" fill="#2e394b"/></g>
<text x="200" y="86" class="op">+</text>
<g transform="translate(220 15)" clip-path="url(#pane)"><rect width="180" height="120" fill="#000"/>
<use href="#arm" fill="#fff"/><use href="#glove" fill="none" stroke="#3b4741" stroke-width="1.5" stroke-dasharray="4 4"/></g>
<text x="420" y="86" class="op">=</text>
<g transform="translate(440 15)" clip-path="url(#pane)"><rect width="180" height="120" fill="#33443c"/>
<use href="#arm" fill="#e7b596"/><rect x="92" y="68" width="120" height="14" fill="#c98f74" opacity=".55" clip-path="url(#skin)"/>
<g clip-path="url(#skin)"><g class="gloss" filter="url(#soft)"><ellipse cx="148" cy="51" rx="46" ry="4.5" fill="#fff"/><ellipse cx="118" cy="60" rx="14" ry="2" fill="#fff" opacity=".7"/></g></g>
<use href="#glove" fill="#1b2230"/><rect x="74" y="32" width="18" height="58" rx="5" fill="#2e394b"/></g>
</svg>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--toolkit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    tk_dir = args.toolkit
    try:
        tk_dir = tk_dir.resolve(strict=True)
    except PermissionError:
        if not tk_dir.is_dir():
            raise
        tk_dir = tk_dir.resolve()
    site = Site(tk_dir)
    site.build()
    out = args.output
    web = out / "site"
    if web.exists():
        shutil.rmtree(web)
    for key, (source, _, _) in site.images.items():
        target = web / "img" / key
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    (web / "index.html").write_text(site.html(False), "utf-8", newline="\n")
    single = out / "OilSkin_Quick_Start.html"
    single.write_text(site.html(True), "utf-8", newline="\n")
    print(f"toolkit {site.version}: {len(site.pages)} pages, {len(site.images)} pictures")
    print(f"site    {web}  index.html {(web / 'index.html').stat().st_size:,} bytes")
    print(f"offline {single}  {single.stat().st_size:,} bytes")
