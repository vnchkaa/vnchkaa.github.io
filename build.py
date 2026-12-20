#!/usr/bin/env python3
"""Сборка сайта-портфолио Вани Демидкина.

Читает папку content/ и собирает готовый сайт в папку docs/.
На GitHub это происходит автоматически после каждого сохранения.
Локально:  pip install markdown pillow  →  python3 build.py
"""
import re, html, json, shutil, hashlib
from pathlib import Path
from datetime import date

import markdown
from PIL import Image, ImageOps

ROOT = Path(__file__).parent
CONTENT = ROOT / "content"
STATIC = ROOT / "static"
OUT = ROOT / "docs"

LANGS = ["ru", "en"]
CATS = ["art", "curating", "education"]
PAGES = ["lectures"]  # отдельные страницы вне «Моих проектов»: content/lectures → /lectures/

T = {
    "ru": {
        "first": "Ваня", "last": "Демидкин", "name": "Ваня Демидкин",
        "cats": {"art": "Художественная деятельность", "curating": "Кураторская деятельность",
                 "education": "Образовательная деятельность"},
        "nav": {"art": "Художественная", "curating": "Кураторская", "education": "Образовательная"},
        "sub": {"author": "Художественные работы", "participant": "Участие в спектаклях и перформансах", None: "Проекты"},
        "cur_projects": "Кураторские проекты", "edu_projects": "Образовательные проекты",
        "other": "En", "more": "Лекции", "photos": "Фото",
        "top": {"projects": "Мои проекты", "publications": "Публикации", "bio": "Обо мне"},
        "meta_note": "*Компания Meta, которой принадлежит Instagram, признана экстремистской и запрещена в РФ.",
    },
    "en": {
        "first": "Vanya", "last": "Demidkin", "name": "Vanya Demidkin",
        "cats": {"art": "Artistic practice", "curating": "Curatorial practice",
                 "education": "Educational practice"},
        "nav": {"art": "Artistic", "curating": "Curatorial", "education": "Educational"},
        "sub": {"author": "Artworks", "participant": "Participation in plays and performances", None: "Projects"},
        "cur_projects": "Curatorial projects", "edu_projects": "Educational projects",
        "other": "Ru", "more": "Lectures", "photos": "Photos",
        "top": {"projects": "My projects", "publications": "Publications", "bio": "About me"},
        "meta_note": "",
    },
}
TYPE_WORDS = {"участие": "participant", "participant": "participant", "авторский": "author", "author": "author"}
DESC_WORDS = ("описание", "description")
MEDIA_WORDS = ("фото", "афиш", "программа", "материалы", "видео", "photo", "poster", "program", "material", "video")


# ---------- чтение файлов ----------
def read_kv(text):
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and ":" in line:
            k, v = line.split(":", 1)
            out[k.strip().lower()] = v.strip()
    return out


def read_md(path):
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    meta = {}
    if text.startswith("---"):
        _, fm, text = text.split("---", 2)
        meta = read_kv(fm)
    return meta, text.strip()


site = read_kv((CONTENT / "site.txt").read_text(encoding="utf-8"))
SITE_URL = site["site_url"].rstrip("/")


def esc(s):
    return html.escape(s or "", quote=True)


def plain(htmltext, n=180):
    s = re.sub(r"<[^>]+>", " ", htmltext or "")
    s = html.unescape(re.sub(r"\s+", " ", s)).strip()
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def first_sentence(htmltext, n=110):
    m0 = re.search(r"<p>(.*?)</p>", htmltext or "", re.S)
    if m0 and len(plain(m0.group(1))) < 60:
        return plain(m0.group(1))
    s = plain(htmltext, 400)
    m = re.match(r"(.+?[.!?…])(\s|$)", s)
    s = m.group(1) if m else s
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


# ---------- фото ----------
def publish_image(src: Path, dst: Path):
    """Копирует фото в сайт, большие — уменьшает до 2000 px. Возвращает (ширина, высота)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        im = ImageOps.exif_transpose(Image.open(src))
    except Exception:
        shutil.copy(src, dst)
        return None
    if max(im.size) > 2000 or src.stat().st_size > 900_000:
        im.thumbnail((2000, 2000))
        if dst.suffix.lower() in (".jpg", ".jpeg"):
            im.convert("RGB").save(dst, quality=82, progressive=True)
        else:
            im.save(dst)
    else:
        shutil.copy(src, dst)
    return im.size


# ---------- Markdown → блоки страницы ----------
MD = markdown.Markdown(extensions=["nl2br", "sane_lists"])


def md_html(text, img_base):
    MD.reset()
    h = MD.convert(text)
    # картинки: относительные имена → путь на сайте
    h = re.sub(r'<img alt="([^"]*)" src="(?!https?:|/)([^"]+)"', lambda m: f'<img alt="{m.group(1)}" src="{img_base}{m.group(2)}"', h)
    # абзац только из картинок → галерея (картинки на соседних строках — один ряд)
    def gallery(m):
        imgs = re.findall(r"<img[^>]+>", m.group(1))
        n = len(imgs)
        cols = 1 if n == 1 else (2 if n in (2, 4) else 3)
        imgs = [i.replace("<img", '<img loading="lazy" decoding="async"').replace(" />", ">") for i in imgs]
        return f'<div class="gallery" style="--cols:{cols}">{"".join(imgs)}</div>'
    h = re.sub(r"<p>((?:\s*<img[^>]+>\s*(?:<br\s*/?>)?\s*)+)</p>", gallery, h)
    # строка только со ссылкой на YouTube → видео
    def video(m):
        y = re.search(r"(?:youtu\.be/|v=|embed/)([\w-]{11})", m.group(1))
        if not y:
            return m.group(0)
        return (f'<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/{y.group(1)}" '
                f'title="YouTube" loading="lazy" allowfullscreen></iframe></div>')
    h = re.sub(r"<p>(?:<a href=\"[^\"]+\">)?(https?://(?:www\.)?(?:youtube\.com|youtu\.be)/\S+?)(?:</a>)?</p>", video, h)
    # внешние ссылки — в новой вкладке
    h = re.sub(r'<a href="(https?:[^"]+)">', r'<a href="\1" target="_blank" rel="noopener">', h)
    return h


def sections(text):
    out, cur = [], {"title": None, "text": []}
    for line in text.split("\n"):
        m = re.match(r"^#{2,3}\s+(.*?)\s*:?\s*$", line)
        if m:
            out.append(cur)
            cur = {"title": m.group(1), "text": []}
        else:
            cur["text"].append(line)
    out.append(cur)
    return [dict(s, text="\n".join(s["text"]).strip()) for s in out if "\n".join(s["text"]).strip()]


# строка списка: «[Название](ссылка) (подпись)», слева можно «Текст: » перед ссылкой
LIST_LINE = re.compile(r"^(?:([^\[\]]*?):\s+)?\[([^\]]+)\]\((\S+?)\)(?:\s*\((.*)\))?$")


def list_table(title, rows):
    html_rows = ""
    for left, name, url, note in rows:
        ext = url.startswith("http") and SITE_URL not in url
        attrs = ' target="_blank" rel="noopener"' if ext else ""
        html_rows += (f'<a class="row" href="{esc(url)}"{attrs}><span class="c-years">{esc(left or "")}</span>'
                      f'<span class="c-main"><span class="r-title">{esc(name)}</span>'
                      + (f'<span class="r-sub">{esc(note)}</span>' if note else "") + '</span></a>')
    return table(esc(title), html_rows)


def structure(text, img_base):
    """lead — крупный текст справа; meta — секции слева; media — фото внизу."""
    lead, meta, media, lists = [], [], [], []
    for s in sections(text):
        lines = [l.strip() for l in s["text"].splitlines() if l.strip()]
        if s["title"] and lines and all(LIST_LINE.match(l) for l in lines):
            lists.append({"title": s["title"], "rows": [LIST_LINE.match(l).groups() for l in lines]})
            continue
        h = md_html(s["text"], img_base)
        t = (s["title"] or "").lower()
        has_media = 'class="gallery"' in h or 'class="video"' in h
        is_desc = s["title"] is None or t.startswith(DESC_WORDS)
        if not has_media:
            (lead if is_desc else meta).append({"title": None if is_desc else s["title"], "html": h})
            continue
        if any(t.startswith(w) for w in MEDIA_WORDS):
            media.append({"title": s["title"], "html": h})
            continue
        # текст из секции — наверх, фото — вниз
        parts = re.split(r'(<div class="(?:gallery|video)".*?</div>(?:</div>)?)', h, flags=re.S)
        txt = "".join(p for p in parts if not p.startswith('<div class="gallery"') and not p.startswith('<div class="video"'))
        med = "".join(p for p in parts if p.startswith('<div class="gallery"') or p.startswith('<div class="video"'))
        if txt.strip():
            (lead if is_desc else meta).append({"title": None if is_desc else s["title"], "html": txt})
        media.append({"title": None, "html": med})
    return {"lead": "".join(x["html"] for x in lead), "meta": meta, "media": media, "lists": lists}


def year_key(years):
    nums = [int(x) if len(x) == 4 else 2000 + int(x) for x in re.findall(r"\d{2,4}", years or "")]
    return (max(nums) if nums else 0, min(nums) if nums else 0)


# ---------- сбор контента ----------
def load_projects():
    items = []
    for folder in sorted((CONTENT / "projects").iterdir()):
            if not folder.is_dir():
                continue
            p = {"slug": folder.name, "folder": folder}
            for lang in LANGS:
                f = folder / f"{lang}.md"
                if not f.exists():
                    continue
                meta, body = read_md(f)
                img_base = f"/media/projects/{folder.name}/"
                d = structure(body, img_base)
                d["title"] = meta.get("title") or folder.name
                d["subtitle"] = meta.get("subtitle", "")
                p[lang] = d
                p.setdefault("years", meta.get("years", ""))
                p.setdefault("sub", TYPE_WORDS.get(meta.get("type", "").lower()))
                if meta.get("cover"):
                    p.setdefault("cover", img_base + meta["cover"])
                p.setdefault("order", meta.get("order"))
                p.setdefault("lists", [x.strip() for x in meta.get("lists", "").split(",") if x.strip() in CATS])
            if "ru" not in p:
                continue
            if not p.get("cover"):
                m = re.search(r'src="(/media/[^"]+)"', "".join(x["html"] for x in p["ru"]["media"]))
                p["cover"] = m.group(1) if m else None
            items.append(p)
    items.sort(key=lambda p: (int(p["order"]) if p.get("order") else 0, year_key(p["years"])), reverse=True)
    return items


def asset_version():
    h = hashlib.md5()
    for f in sorted(STATIC.rglob("*")):
        if f.is_file():
            h.update(f.read_bytes())
    return h.hexdigest()[:8]


VER = asset_version()


def prefix(lang):
    return "/" if lang == "ru" else "/en/"


def page(lang, path, title, description, body, image=None, alt_path=None, extra_head="", body_class=""):
    t = T[lang]
    other = "en" if lang == "ru" else "ru"
    alt_path = path if alt_path is None else alt_path
    url = SITE_URL + prefix(lang) + path
    alt_url = SITE_URL + prefix(other) + alt_path
    ru_url = url if lang == "ru" else alt_url
    en_url = url if lang == "en" else alt_url
    full_title = title if title == t["name"] else f"{title} — {t['name']}"
    og_tags = (f'<meta property="og:image" content="{SITE_URL + image}">\n<meta name="twitter:card" content="summary_large_image">'
               if image else '<meta name="twitter:card" content="summary">')
    nav = ""
    for key in ("projects", "publications", "bio"):
        active = path.startswith(key + "/") or (key == "projects" and path.split("/")[0] in CATS)
        cur = ' aria-current="page"' if active else ""
        nav += f'<a href="{prefix(lang)}{key}/"{cur}>{t["top"][key]}</a>'
    cls = body_class or ("home" if path == "" else "")
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="ru" href="{ru_url}">
<link rel="alternate" hreflang="en" href="{en_url}">
<link rel="alternate" hreflang="x-default" href="{ru_url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{t['name']}">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{url}">
<meta property="og:locale" content="{'ru_RU' if lang == 'ru' else 'en_US'}">
{og_tags}
<link rel="icon" href="/static/favicon.svg?v={VER}" type="image/svg+xml">
<link rel="preload" href="/static/fonts/inter-cyrillic-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/static/fonts/inter-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/static/style.css?v={VER}">
{extra_head}
</head>
<body class="{cls}">
<header class="site-header">
  <a class="h-name" href="{prefix(lang)}">{t['name']}</a>
  <nav class="nav" aria-label="{'Разделы' if lang == 'ru' else 'Sections'}">{nav}</nav>
  <a class="lang" href="{prefix(other)}{alt_path}" hreflang="{other}" lang="{other}">{t['other']}</a>
</header>
<main>
{body}
</main>
<footer class="site-footer">
  <a href="mailto:{site['email']}">{site['email']}</a>
  <div class="f-social">
    <p class="f-links"><a href="{site['instagram']}" rel="me" target="_blank">Instagram{'*' if t['meta_note'] else ''}</a><span class="sep">|</span><a href="{site['telegram']}" rel="me" target="_blank">Telegram</a><span class="sep">|</span><a href="{site['youtube']}" rel="me" target="_blank">YouTube</a></p>
    {('<p class="f-note">' + t['meta_note'].replace('Instagram, ', 'Instagram, <br class="f-br">') + '</p>') if t['meta_note'] else ''}
  </div>
</footer>
<script src="/static/lightbox.js?v={VER}" defer></script>
</body>
</html>
"""


SHORT_WORDS = re.compile(r"(?<![\w\-])((?:[А-Яа-яЁё]{1,2}|[Дд]ля|[Бб]ез|[Пп]од|[Нн]ад|[Пп]ри|[Пп]ро|[Оо]бо|[Ии]зо|[Пп]ред)) (?=[\w«(\[\"“])")


def typo(text):
    """Тире между цифрами — с отступом; короткие слова (предлоги, союзы) не остаются в конце строки."""
    text = re.sub(r"(?<=\d)–(?=\d)", '<span class="dash">–</span>', text)
    return SHORT_WORDS.sub("\\1\u00a0", text)


def space_dashes(html_text):
    """Тире между цифрами (2019–2021) — в отдельный span с отступом в 1px; только в тексте, не в атрибутах и скриптах."""
    out, pos = [], 0
    for m in re.finditer(r"<(script|style|title)\b.*?</\1>|<[^>]*>", html_text, flags=re.S):
        out.append(typo(html_text[pos:m.start()]))
        out.append(m.group(0)); pos = m.end()
    out.append(typo(html_text[pos:]))
    return "".join(out)


def write(path, text):
    p = OUT / path.lstrip("/")
    if path.endswith("/") or path == "":
        p = p / "index.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.suffix == ".html":
        text = space_dashes(text)
    p.write_text(text, encoding="utf-8")


def table(label, rows_html, extra_class=""):
    return f'<section class="table {extra_class}"><h2 class="t-label">{label}</h2>{rows_html}</section>'


def project_body(lang, cat, d, years, wide=False):
    t = T[lang]
    meta = ""
    for m in d.get("meta", []):
        head = "<h3>" + esc(m["title"]) + "</h3>" if m["title"] else ""
        meta += '<div class="m-block">' + head + m["html"] + "</div>"
    media = "".join(table(esc(m["title"] or t["photos"]), f'<div class="media">{m["html"]}</div>', "t-media")
                    for m in d.get("media", []) if m["html"].strip())
    grey = f'<span class="grey">{esc(years)}</span>' if years else ""
    return f"""
<article class="project">
  <section class="hero hero-section"><h1 class="big"><span>{esc(d['title'])}</span>{grey}</h1></section>
  <section class="split{' wide' if wide else ''}">
    <div class="meta">
      {meta}
    </div>
    <div class="lead">{d['lead']}</div>
  </section>
  {"".join(list_table(l["title"], l["rows"]) for l in d.get("lists", []))}
  {media}
</article>
"""


def cat_lists(lang, cat, projects, special):
    t = T[lang]
    items = [p for p in projects if cat in p["lists"] and p.get(lang)]
    groups = [("author", [p for p in items if p.get("sub") != "participant"]),
              ("participant", [p for p in items if p.get("sub") == "participant"])] \
        if cat == "art" else [(None, items)]
    lists = ""
    for sub, group in groups:
        if group:
            label = t["sub"][sub] if sub else {"curating": t["cur_projects"], "education": t["edu_projects"]}.get(cat, t["sub"][None])
            lists += table(label, "".join(
                f'<a class="row" href="{prefix(lang)}projects/{p["slug"]}/">'
                f'<span class="c-years">{esc(p["years"])}</span>'
                f'<span class="c-main"><span class="r-title">{esc(p[lang]["title"])}</span>'
                f'<span class="r-sub">{esc(p[lang]["subtitle"] or first_sentence(p[lang]["lead"]))}</span></span></a>'
                for p in group))
    return f'<section class="cat" id="{cat}">{lists}</section>'


def split_sections(md):
    intro, *parts = re.split(r"^##\s+", md, flags=re.M)
    out = []
    for part in parts:
        title, _, rest = part.partition("\n")
        out.append((title.strip(), rest.strip()))
    return intro.strip(), out


def publications_body(md):
    """Строки вида «Издание: [Название](ссылка) (примечание)» → таблица."""
    intro, parts = split_sections(md)
    lead = md_html(intro, "/")
    html_out = f'<section class="split"><div class="meta"></div><div class="lead">{lead}</div></section>' if intro.strip() else ""
    for title, rest in parts:
        rows = ""
        for line in rest.splitlines():
            line = line.strip()
            if not line:
                continue
            def inline(x):
                return re.sub(r"^<p>|</p>$", "", md_html(x, "/").strip())
            pm = re.match(r"^\[([^\]]+)\]\((\S+?)\)\s*[—–-]\s*(.+)$", line)
            if pm:
                name, url, rest = pm.groups()
                rows += (f'<div class="row"><span class="c-years"><a href="{esc(url)}" target="_blank" rel="noopener">{esc(name)}</a></span>'
                         f'<span class="c-main">{inline(rest)}</span></div>')
                continue
            m = re.match(r"^([^\[\]]*?):\s*\[(.+?)\]\((\S+?)\)\s*(.*)$", line)
            if m:
                src, name, url, note = m.groups()
                note = note.strip().strip("()")
                rows += (f'<a class="row" href="{esc(url)}" target="_blank" rel="noopener">'
                         f'<span class="c-years">{esc(src)}</span><span class="c-main"><span class="r-title">{esc(name)}</span>'
                         + (f'<span class="r-sub">{"<br>".join(esc(x) for x in note.split(" // "))}</span>' if note else "") + '</span></a>')
            else:
                rows += f'<div class="row"><span class="c-years"></span><span class="c-main">{inline(line)}</span></div>'
        html_out += table(esc(title), rows)
    return html_out, lead


def bio_body(md):
    """Разделы «## Название (годы)» → таблица: годы слева, текст справа."""
    intro, parts = split_sections(md)
    lead = md_html(intro, "/")
    html_out = f'<section class="split"><div class="meta"></div><div class="lead">{lead}</div></section>' if intro.strip() else ""
    for title, rest in parts:
        m = re.match(r"^(.*?)\s*\(([^()]*\d[^()]*)\)$", title)
        name, years = (m.group(1), m.group(2)) if m else (title, "")
        html_out += table(esc(name), f'<div class="row bio-row"><span class="c-years">{esc(years)}</span>'
                                     f'<div class="c-main prose-text">{md_html(rest, "/")}</div></div>')
    return html_out, lead


def to_top(lang):
    label = "Вернуться наверх" if lang == "ru" else "Back to top"
    arrow = ('<svg class="arrow" viewBox="0 0 12 14" aria-hidden="true">'
             '<path d="M6 13V1.6M1 6.4 6 1.4l5 5" fill="none" stroke="currentColor" stroke-width="1.7"/></svg>')
    return f'<p class="to-top"><a href="#top">{label}&nbsp;{arrow}</a></p>'


def redirect(to):
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="robots" content="noindex">'
            f'<link rel="canonical" href="{SITE_URL}{to.split("#")[0]}">'
            f'<meta http-equiv="refresh" content="0; url={to}"><script>location.replace("{to}")</script></head>'
            f'<body><a href="{to}">{to}</a></body></html>')


def build():
    projects = load_projects()
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(STATIC, OUT / "static")

    # фото всех проектов и страниц
    for sect, folders in (("projects", list((CONTENT / "projects").iterdir())), ("", [CONTENT / k for k in PAGES])):
        for folder in folders:
            if folder.is_dir():
                for f in folder.iterdir():
                    if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
                        publish_image(f, OUT / "media" / sect / folder.name / f.name if sect else OUT / "media" / folder.name / f.name)

    special = {}
    for key in PAGES:
        folder = CONTENT / key
        special[key] = {}
        for lang in LANGS:
            meta, body = read_md(folder / f"{lang}.md")
            d = structure(body, f"/media/{key}/")
            d["title"] = meta.get("title", key)
            special[key][lang] = d

    urls = []
    for lang in LANGS:
        t = T[lang]
        hmeta, hbody = read_md(CONTENT / "home" / f"{lang}.md")
        bio_md, *cv_parts = re.split(r"^##\s+", hbody, flags=re.M)

        # ---------- Главная ----------
        note = "*" if t["meta_note"] else ""
        footnote = '<p class="footnote">' + t["meta_note"] + "</p>" if t["meta_note"] else ""
        links = (f'<a href="{site["instagram"]}" rel="me" target="_blank">Instagram{note}</a><span class="sep">|</span>'
                 f'<a href="{site["telegram"]}" rel="me" target="_blank">Telegram</a><span class="sep">|</span>'
                 f'<a href="{site["youtube"]}" rel="me" target="_blank">YouTube</a>')
        cv = ""
        for part in cv_parts:
            title, _, rows = part.partition("\n")
            rows_html = ""
            for line in rows.strip().splitlines():
                c = [esc(x.strip()) for x in line.split("|")] + ["", "", ""]
                if line.strip():
                    rows_html += (f'<div class="row"><span class="c-years">{c[0]}</span><span class="c-main">'
                                  f'<span class="r-title">{c[1]}</span><span class="r-sub">{c[2]}</span></span></div>')
            cv += table(esc(title.strip()), rows_html)
        bio = md_html(bio_md.strip(), "/")
        body = f"""
<section class="hero hero-section">
  <h1 class="big"><span>{t['name']}</span><span class="grey">{esc(hmeta.get('role', ''))}</span></h1>
</section>
<section class="split">
  <div class="meta">
    <p class="links">{links}</p>
    {footnote}
  </div>
  <div class="lead">{bio}</div>
</section>
"""
        person = {
            "@context": "https://schema.org", "@type": "Person", "name": t["name"],
            "alternateName": ["Ваня Демидкин", "Vanya Demidkin", "Ivan Demidkin", "Иван Демидкин"],
            "jobTitle": hmeta.get("role", ""), "url": SITE_URL + prefix(lang),
            "sameAs": [site["instagram"], site["telegram"], site["youtube"]],
        }
        ld = f'<script type="application/ld+json">{json.dumps(person, ensure_ascii=False)}</script>'
        write(prefix(lang), page(lang, "", t["name"], plain(bio, 160), body, extra_head=ld))
        urls.append(prefix(lang))

        # ---------- Проекты: все разделы на одной странице ----------
        sections = "".join(cat_lists(lang, c, projects, special) for c in CATS)
        body = f'<section class="hero hero-section"><h1 class="big"><span>{t["top"]["projects"]}</span></h1></section>{sections}'
        desc = "; ".join(t["cats"][c] for c in CATS)
        body += to_top(lang)
        write(f"{prefix(lang)}projects/", page(lang, "projects/", t["top"]["projects"], desc, body))
        urls.append(f"{prefix(lang)}projects/")

        # ---------- Публикации и биография ----------
        for key, render in (("publications", publications_body), ("bio", bio_body)):
            meta, md = read_md(CONTENT / key / f"{lang}.md")
            title = meta.get("title") or t["top"][key]
            body, lead = render(md)
            if key == "bio":
                body += cv
            body = f'<section class="hero hero-section"><h1 class="big"><span>{esc(title)}</span></h1></section>{body}{to_top(lang)}'
            write(f"{prefix(lang)}{key}/", page(lang, f"{key}/", title, plain(lead, 160) or {("publications", "ru"): "Интервью, рецензии, подкасты, статьи и редактура — Ваня Демидкин",
                 ("publications", "en"): "Interviews, reviews, podcasts, articles and editing — Vanya Demidkin",
                 ("bio", "ru"): "Биография Вани Демидкина — художника и куратора, работающего с театром и перформансом",
                 ("bio", "en"): "Biography of Vanya Demidkin, an artist and curator working with theatre and performance"}[(key, lang)], body))
            urls.append(f"{prefix(lang)}{key}/")
        write(f"{prefix(lang)}education/texts/", redirect(f"{prefix(lang)}publications/"))

        for cat in CATS:
            # старый адрес раздела ведёт на нужное место страницы «Проекты»
            write(f"{prefix(lang)}{cat}/", redirect(f"{prefix(lang)}projects/#{cat}"))
        for p in projects:
            if not p.get(lang):
                continue
            d = p[lang]
            path = f"projects/{p['slug']}/"
            other = "en" if lang == "ru" else "ru"
            alt = path if p.get(other) else "projects/"
            write(f"{prefix(lang)}{path}", page(lang, path, d["title"], plain(d["lead"]) or d.get("subtitle", ""),
                                                project_body(lang, (p["lists"] or ["art"])[0], d, p["years"]),
                                                image=p.get("cover"), alt_path=alt))
            urls.append(f"{prefix(lang)}{path}")
            # старые адреса (/art/…, /curating/…, /education/…) перебрасывают на новый
            for cat in p["lists"]:
                write(f"{prefix(lang)}{cat}/{p['slug']}/", redirect(f"{prefix(lang)}{path}"))

        for key in PAGES:
            d = special[key][lang]
            path = f"{key}/"
            write(f"{prefix(lang)}education/{key}/", redirect(f"{prefix(lang)}{path}"))
            write(f"{prefix(lang)}{path}", page(lang, path, d["title"], plain(d["lead"]) or d.get("subtitle", ""),
                                                project_body(lang, "education", d, "", wide=True)))
            urls.append(f"{prefix(lang)}{path}")

    body = ('<section class="hero"><h1 class="big"><span>404</span><span class="grey">Страница не найдена · Page not found</span></h1></section>'
            '<p><a href="/">На главную</a> · <a href="/en/">Home</a></p>')
    (OUT / "404.html").write_text(page("ru", "", "404", "Страница не найдена", body, body_class="notfound"), encoding="utf-8")

    today = date.today().isoformat()
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"<url><loc>{SITE_URL}{u}</loc><lastmod>{today}</lastmod></url>" for u in urls]
    sm.append("</urlset>")
    (OUT / "sitemap.xml").write_text("\n".join(sm), encoding="utf-8")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n", encoding="utf-8")
    (OUT / ".nojekyll").write_text("")
    if site.get("custom_domain"):
        (OUT / "CNAME").write_text(site["custom_domain"] + "\n")
    missing = [f'projects/{p["slug"]}' for p in projects if not p.get("en")]
    print(f"Готово: {len(urls)} страниц. Без английской версии: {len(missing)}")
    for m in missing:
        print("  ", m)


if __name__ == "__main__":
    build()
