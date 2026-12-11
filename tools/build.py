#!/usr/bin/env python3
"""work.json から、このサイトのHTMLをすべて生成します。

使い方（リポジトリのルートで）:
    python3 tools/build.py

生成されるもの:
    index.html（作品トップ）、illustrations.html（イラスト集）、
    episodes/episodeNN.html（各話）、volumes/volumeNN.html（単行本）、
    reader.html（昔のURL用の転送ページ）、404.html

編集してよいのは work.json、css/、js/ です。生成されたHTMLは直接編集しないでください。

画像の置き場所（既存の画像はそのまま使います）:
    images/pages/episodeNN-PPP.jpg   各話のページ（話2桁-ページ3桁。webpでも可）
    images/pages/volumeNN-001.jpg など 単行本の表紙・目次・巻末ページ
    images/thumbs/episodeNN.jpg      話一覧のサムネイル
    images/thumbs/volumeNN.jpg       コミックス一覧・トップの表紙
    images/illustrations/illustration-001.jpg  イラスト集
    images/related/                  「同じ作者の作品」の表紙

新しい話を追加するとき:
  1. 画像を置く（上の命名規則）
  2. work.json の "episodes" に { "no": 83, "title": "…" } を足し、
     該当する巻の "layout" に 83 を足す（新しい巻は "volumes" に追加）
  3. python3 tools/build.py
ページ数は画像の枚数から自動で数えます。
"""
import glob, hashlib, html, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
e = html.escape

data = json.load(open("work.json", encoding="utf-8"))
site, work = data["site"], data["work"]
episodes, volumes = data["episodes"], data.get("volumes", [])
related, site_link, illus = data.get("related", []), data.get("site_link"), data.get("illustrations")
BASE = site["url"].rstrip("/") + "/"
TITLE = work["title"]
TITLE_HTML = "<br>".join(e(x) for x in work["title_break"].split("|")) if work.get("title_break") else e(TITLE)
KICKER_HTML = f'<div class="jp-kicker">{e(work["kicker"])}</div>' if work.get("kicker") else ""
CATCH_HTML = ('<p class="jp-catch">' + '<span class="catch-br"></span>'.join(e(x) for x in work["catch_copy"].split("|")) + '</p>') if work.get("catch_copy") else ""
PER_RANGE = 50


def ver(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()[:8]


# りんごちゃんが顔を出すアニメーション（リアルりんごちゃん：ringo-real-down / ringo-real-flex の2枚）
RAYS_SVG = '''<svg class="rp-rays" viewBox="0 0 240 240" aria-hidden="true"><defs><radialGradient id="rp-rayfade" cx="120" cy="150" r="112" gradientUnits="userSpaceOnUse"><stop offset=".45" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient><mask id="rp-raymask" maskUnits="userSpaceOnUse" x="0" y="0" width="240" height="240"><rect width="240" height="240" fill="url(#rp-rayfade)"/></mask><filter id="rp-wob"><feTurbulence type="fractalNoise" baseFrequency=".04" numOctaves="2" seed="3"/><feDisplacementMap in="SourceGraphic" scale="4"/></filter></defs><g mask="url(#rp-raymask)" filter="url(#rp-wob)" opacity=".75"><path d="M120 150 L-29 171 L-30 154 Z" fill="#e2483d"/><path d="M120 150 L-30 140 L-27 123 Z" fill="#f2c335"/><path d="M120 150 L-24 109 L-19 93 Z" fill="#e2483d"/><path d="M120 150 L-12 80 L-4 65 Z" fill="#f2c335"/><path d="M120 150 L5 54 L17 41 Z" fill="#e2483d"/><path d="M120 150 L28 32 L42 22 Z" fill="#f2c335"/><path d="M120 150 L54 15 L70 9 Z" fill="#e2483d"/><path d="M120 150 L84 4 L100 1 Z" fill="#f2c335"/><path d="M120 150 L115 0 L132 0 Z" fill="#e2483d"/><path d="M120 150 L146 2 L163 6 Z" fill="#f2c335"/><path d="M120 150 L176 11 L192 18 Z" fill="#e2483d"/><path d="M120 150 L204 26 L217 36 Z" fill="#f2c335"/><path d="M120 150 L228 46 L239 59 Z" fill="#e2483d"/><path d="M120 150 L247 71 L255 85 Z" fill="#f2c335"/><path d="M120 150 L261 99 L266 115 Z" fill="#e2483d"/><path d="M120 150 L269 129 L270 146 Z" fill="#f2c335"/></g></svg>'''
PEEK_HTML = ('<button type="button" class="ringo-peek" aria-label="りんごちゃん（タップするともう一度出てくる）">'
             '<span class="rp-mover">' + RAYS_SVG + '<span class="rp-fig"><img class="rp-down" src="images/work/ringo-real-down.webp" alt="">'
             '<img class="rp-flex" src="images/work/ringo-real-flex.webp" alt=""></span></span></button>'
             ) if os.path.exists("images/work/ringo-real-down.webp") else ""


AUTHOR_IMG = (f'<span class="bird-anim" role="img" aria-label="{e(work["author_portrait_alt"])}"><span class="bird-move">'
              f'<img src="images/work/author-portrait.webp" alt=""><img class="bird-blink" src="images/work/author-portrait-blink.webp" alt=""></span></span>'
              if os.path.exists("images/work/author-portrait-blink.webp") else
              f'<img src="images/work/author-portrait.webp" alt="{e(work["author_portrait_alt"])}">')


def img(base):
    """拡張子なしのパスから、実在する画像（webp優先）のパスを返す"""
    for ext in ("webp", "jpg", "png"):
        if os.path.exists(f"{base}.{ext}"):
            return f"{base}.{ext}"
    sys.exit(f"エラー: 画像が見つかりません: {base}.jpg（または .webp）")


def episode_files(no):
    """images/pages/episodeNN-*.* をページ順に返す（拡張子なし）"""
    stems = set()
    for ext in ("webp", "jpg", "png"):
        for p in glob.glob(f"images/pages/episode{no:02d}-*.{ext}"):
            stems.add(os.path.splitext(os.path.basename(p))[0])
    if not stems:
        sys.exit(f"エラー: images/pages/episode{no:02d}-001.jpg などがありません")
    return sorted(stems)


ep_files = {ep["no"]: episode_files(ep["no"]) for ep in episodes}
ep_by_no = {ep["no"]: ep for ep in episodes}
vol_of_ep = {}
for v in volumes:
    for item in v["layout"]:
        if isinstance(item, int):
            vol_of_ep[item] = v


def volume_files(v):
    out = []
    for item in v["layout"]:
        out += ep_files[item] if isinstance(item, int) else [item]
    return out


V_CSS = ver("css/style.css")
V_VIEWER = ver("js/viewer.js")
V_TOP = ver("js/top.js")


def head(title, desc, url, typ, prefix="", extra_css="", theme=False, main_css=True):
    return f'''<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{'<meta name="theme-color" content="#111111">' if theme else ''}
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{typ}">
<meta property="og:site_name" content="{e(site["name"])}">
<meta property="og:locale" content="ja_JP">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE}images/ogp/default.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{e(TITLE)}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{prefix}assets/favicon.svg" type="image/svg+xml">
{f'<link rel="stylesheet" href="{prefix}css/style.css?v={V_CSS}">' if main_css else ''}{extra_css}</head>
'''


def characters_html():
    """登場人物（work.json の characters）。なければ何も出さない。"""
    chars = data.get("characters") or []
    if not chars:
        return ""
    cards = []
    for c in chars:
        role = f'<span class="char-role">{e(c["role"])}</span>' if c.get("role") else ""
        reading = f'<span class="char-reading">{e(c["reading"])}</span>' if c.get("reading") else ""
        note = f'<p class="char-note">{e(c["note"])}</p>' if c.get("note") else ""
        links = "".join(
            f'<a class="char-cameo" href="{e(x["url"])}" target="_blank" rel="noopener">'
            + (f'<img src="{img("images/related/" + x["icon"])}" alt="">' if x.get("icon") else "")
            + f'<span>{e(x["title"])}</span><i aria-hidden="true">›</i></a>'
            for x in c.get("cameo", []))
        cameo = f'<span class="char-cameo-head">ほかの作品でも会える</span>{links}' if links else ""
        cards.append(
            f'<li class="char-card{" is-main" if c.get("main") else ""}">'
            f'<img src="{img("images/characters/" + c["image"])}" alt="{e(c["name"])}" loading="lazy">'
            f'{role}<strong class="char-name">{e(c["name"])}</strong>{reading}'
            f'<p class="char-desc">{e(c["desc"])}</p>{note}<div class="char-cameos">{cameo}</div></li>')
    return f'<div class="info-section char-section"><h2>登場人物</h2><ul class="char-list">{"".join(cards)}</ul></div>'

SUMMARY_HTML = f'<p class="work-summary">{e(work["summary"])}</p>' if work.get("summary") else ""


def index_page():
    first, last = episodes[0], episodes[-1]
    n_ep, n_vol = len(episodes), len(volumes)
    cover1 = img(f"images/thumbs/volume{volumes[0]['no']:02d}")
    ranges = ""
    if n_ep > PER_RANGE:
        btns = []
        for st in range(1, n_ep + 1, PER_RANGE):
            act = st == 1
            btns.append(f'<button class="range-btn{" active" if act else ""} episode-range-btn" aria-pressed="{str(act).lower()}" '
                        f'data-range-end="{st + PER_RANGE - 1}" data-range-start="{st}" type="button">{st}-{min(st + PER_RANGE - 1, n_ep)}</button>')
        ranges = f'<div class="range-bar" aria-label="話数範囲" role="group">{"".join(btns)}</div>'
    rows = "".join(
        f'<a class="episode-row" data-episode="{ep["no"]}" href="episodes/episode{ep["no"]:02d}.html"{" hidden" if ep["no"] > PER_RANGE else ""}>'
        f'<img class="episode-thumb" src="{img(f"images/thumbs/episode{ep["no"]:02d}")}" alt="第{ep["no"]}話扉絵">'
        f'<div class="episode-meta"><div class="episode-title">第{ep["no"]}話 <span>{e(ep["title"])}</span></div></div>'
        f'<div class="episode-read">読む</div></a>' for ep in episodes)
    tiles = ""
    for v in volumes:
        n = v["no"]
        pages = len(volume_files(v))
        tiles += (f'<a class="volume-tile" data-volume="{n}" href="volumes/volume{n:02d}.html"><img src="{img(f"images/thumbs/volume{n:02d}")}" alt="{e(TITLE)} 第{n}巻表紙">'
                  f'<div><strong>第{n}巻</strong><span>全{pages}ページ・第{v["episodes"][0]}〜{v["episodes"][-1]}話収録</span></div></a>')
    tab = ' target="_blank" rel="noopener"'
    def rail_card(r):
        badge = f'<span class="rail-badge">{e(r["badge"])}</span>' if r.get("badge") else ""
        tags = "".join(f"<span>{e(t)}</span>" for t in r.get("tags", []))
        year = f'<span class="rail-year">{e(r["year"])}</span>' if r.get("year") else ""
        author = f'<span class="rail-author">作者：{e(r["author"])}</span>' if r.get("author") and r["author"] != work["author"] else ""
        inner = (f'<span class="rail-cover"><img loading="lazy" src="images/related/{r["cover"]}" alt="{e(r["cover_alt"])}">{badge}</span>'
                 f'<strong class="rail-title">{e(r["title"])}</strong>{year}{author}<span class="rail-tags">{tags}</span>')
        if r.get("url"):
            return f'<a class="rail-card" href="{e(r["url"])}"{tab if r.get("new_tab") else ""}>{inner}</a>'
        return f'<div class="rail-card is-static">{inner}</div>'
    cards = '<div class="work-rail">' + "".join(rail_card(r) for r in related) + "</div>"
    related_html = f'<div class="info-section"><h2>同じ作者の作品</h2>{cards}</div>' if cards else ""
    illus_html = ""
    if illus:
        illus_html = (f'<div class="info-section"><h2>イラスト集</h2>'
                      f'<a class="illustration-gallery-link" href="illustrations.html">'
                      f'<img src="{img("images/illustrations/illustration-%03d" % illus["cover"])}" alt="{e(illus["title"])}の表紙">'
                      f'<div><strong>{e(illus["title"])}</strong><p>{e(illus["summary"])}</p><span>イラスト集を見る ›</span></div></a></div>')
    footer_link = f' ｜ <a href="{e(site_link["url"])}" target="_blank" rel="noopener">{e(site_link["title"])}</a>' if site_link else ""
    return head(f'{TITLE} | {work["author"]}', site["description"], BASE, "website") + f'''<body class="top-page"><div class="jp-shell">
<section class="jp-hero"><img src="{cover1}" alt="{e(TITLE)} 第1巻表紙"><div class="jp-hero-right"><div class="jp-hero-text">{KICKER_HTML}<div class="jp-logo">{TITLE_HTML}</div>{CATCH_HTML}</div>{PEEK_HTML}</div></section>
<section class="jp-info"><h1 class="jp-title">{TITLE_HTML}</h1><div class="jp-author">{e(work["author"])}</div><div class="jp-tags"><span>オリジナル漫画</span><span>全{n_ep}話</span><span>{e(work["status"].split("・")[0])}</span></div><div class="jp-actions"><a class="jp-btn primary" href="episodes/episode{first["no"]:02d}.html">第{first["no"]}話から読む</a><a class="jp-btn" href="episodes/episode{last["no"]:02d}.html">最新話から読む</a></div></section>
<nav class="jp-tabs" aria-label="作品メニュー"><button class="jp-tab active" data-tab="episodes">話</button><button class="jp-tab" data-tab="volumes">コミックス</button><button class="jp-tab" data-tab="about">作品情報</button></nav>
<section id="episodes" class="jp-panel active" data-per-range="{PER_RANGE}"><div class="episode-sort-header"><span>全{n_ep}話</span><div class="sort-switch"><button type="button" class="sort-btn active" data-sort="episode" data-order="asc">1話から</button><span>|</span><button type="button" class="sort-btn" data-sort="episode" data-order="desc">最新話から</button></div></div>{ranges}<a class="latest-link" href="episodes/episode{last["no"]:02d}.html">最新話 第{last["no"]}話を読む</a><div class="episode-list">{rows}</div></section>
<section id="volumes" class="jp-panel"><div class="comics-header"><span>全{n_vol}巻</span><div class="sort-switch"><button type="button" class="sort-btn active" data-sort="volume" data-order="asc">1巻から</button><span>|</span><button type="button" class="sort-btn" data-sort="volume" data-order="desc">最新巻から</button></div></div><a class="latest-link" href="volumes/volume{volumes[-1]["no"]:02d}.html">最新巻 第{volumes[-1]["no"]}巻を読む</a><div class="volume-list">{tiles}</div></section>
<section id="about" class="jp-panel info-panel"><div class="work-intro"><div class="work-catch">{e(TITLE)}</div>{SUMMARY_HTML}<div class="author-profile">{AUTHOR_IMG}<div><span>作者</span><strong>{e(work["author"])}</strong></div></div></div>{characters_html()}{illus_html}{related_html}</section>
</div><footer>{e(site["copyright"])}{footer_link}</footer>
<script src="js/top.js?v={V_TOP}"></script></body></html>
'''


def pages_html(items, eager):
    out = []
    for i, (src, alt) in enumerate(items):
        lazy = "" if i < eager else ' loading="lazy"'
        out.append(f'<div class="manga-page"><img{lazy} src="../images/pages/{src}" alt="{e(alt)}"></div>')
    return "".join(out)


def reader_page(title, page_title, desc, url, files, vol, volume_reader, back_href, back_text):
    items = [(img("images/pages/" + f).split("/", 2)[2], f"{title} ページ{i + 1}") for i, f in enumerate(files)]
    vattr = f' data-volume-href="../volumes/volume{vol["no"]:02d}.html" data-volume-label="第{vol["no"]}巻"' if vol else ""
    return (head(page_title, desc, url, "article", prefix="../", theme=True)
            + f'<body class="reader-page"><header class="reader-bar"><div class="reader-bar-inner"><div class="reader-title"><a href="{back_href}" id="context-back">{back_text}</a> <span id="reader-title">{e(title)}</span></div>'
              f'<div class="reader-controls"><button class="small-btn" id="top" type="button">先頭へ</button></div></div>'
              f'<div class="progress" aria-hidden="true"><div id="progress-fill"></div></div></header>'
              f'<main class="viewer" data-volume-reader="{str(volume_reader).lower()}"{vattr} id="viewer">{pages_html(items, 3)}</main>'
              f'<div class="page-nav"><button id="prev" type="button">← 次のページ</button><button id="next" type="button">前のページ →</button></div>'
              f'<div class="counter" id="counter">1 / {len(files)}</div>'
              f'<div class="reader-footer"><a href="../index.html">作品トップへ戻る</a></div>'
              f'<script src="../js/viewer.js?v={V_VIEWER}"></script></body></html>\n')


def episode_page(ep):
    no = ep["no"]
    title = f'第{no}話 {ep["title"]}'
    return reader_page(title, f'{title} | {TITLE}', f'オリジナル漫画『{TITLE}』{title}',
                       f"{BASE}episodes/episode{no:02d}.html", ep_files[no], vol_of_ep.get(no), False,
                       "../index.html", "← 作品トップへ")


def volume_page(v):
    no = v["no"]
    title = f'第{no}巻'
    return reader_page(title, f'{title} | {TITLE}', f'オリジナル漫画『{TITLE}』{title}',
                       f"{BASE}volumes/volume{no:02d}.html", volume_files(v), None, v.get("spread_from_cover", True),
                       "../index.html#volumes", "← 作品トップへ")


def illustrations_page():
    d = f'data-groups="{e(json.dumps(illus["groups"]))}" data-total="{illus["count"]}" data-base="images/illustrations/"'
    return (head(f'{illus["title"]} | {TITLE}', f'{TITLE}のイラスト集（全{illus["count"]}ページ）', f"{BASE}illustrations.html", "article",
                 extra_css=f'<link rel="stylesheet" href="css/illustrations.css?v={ver("css/illustrations.css")}">', main_css=False)
            + f'''<body><header><a href="index.html#about">‹ 作品情報に戻る</a><strong>{e(illus["title"])}</strong></header>
<main><div id="spread" aria-live="polite" {d}></div></main>
<footer><button id="next" type="button">次へ</button><span id="counter"></span><button id="prev" type="button">前へ</button></footer>
<script src="js/illustrations.js?v={ver("js/illustrations.js")}"></script></body></html>
''')


def redirect_page():
    """昔のURL（reader.html?mode=episode3 など）から新しいページへ転送する"""
    return f'''<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>{e(TITLE)}</title></head>
<body><p><a href="index.html">作品トップへ</a></p>
<script>
(function(){{var q=new URLSearchParams(location.search),m=q.get('mode')||'volume',x=/^episode(\\d+)$/.exec(m),y=/^volume(\\d*)$/.exec(m),t='index.html';
if(x)t='episodes/episode'+('0'+x[1]).slice(-2)+'.html';else if(y)t='volumes/volume'+('0'+(y[1]||'1')).slice(-2)+'.html';
if(q.get('from'))t+=(t.indexOf('?')<0?'?':'&')+'from='+encodeURIComponent(q.get('from'));
location.replace(t)}})();
</script></body></html>
'''


def not_found_page():
    return f'''<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>ページが見つかりません | {e(TITLE)}</title>
<link rel="icon" href="{BASE}assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{BASE}css/style.css?v={V_CSS}"></head>
<body class="top-page"><div class="jp-shell"><div class="nf">
<p class="nf-code" aria-hidden="true">404</p>
<h1>ページが見つかりません</h1>
<p>URLがまちがっているか、ページが移動したのかもしれません。</p>
<div class="jp-actions" style="justify-content:center"><a class="jp-btn primary" href="{BASE}">{e(TITLE)}のトップへ</a></div>
</div></div><footer>{e(site["copyright"])}</footer></body></html>
'''


def write(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    open(path, "w", encoding="utf-8", newline="\n").write(text)


write("index.html", index_page())
if illus:
    write("illustrations.html", illustrations_page())
for ep in episodes:
    write(f"episodes/episode{ep['no']:02d}.html", episode_page(ep))
for v in volumes:
    write(f"volumes/volume{v['no']:02d}.html", volume_page(v))
write("reader.html", redirect_page())
write("404.html", not_found_page())
print(f"完了: index.html, illustrations.html, 話{len(episodes)}・巻{len(volumes)}, reader.html, 404.html")
