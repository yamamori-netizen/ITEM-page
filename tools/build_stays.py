#!/usr/bin/env python3
"""泊まった宿のページを stays.json から作る（2026-12-23 本人「泊まった宿のページはブログ風がいい」）。

作るもの:
  stay.html                 … 宿の一覧（記事へのリンク）
  stay/<slug>/index.html    … 1軒1記事のブログ風ページ
  stay/index.html           … /stay/ で開いた時に stay.html へ移す

使い方: リポジトリの一番上で  python3 tools/build_stays.py
stays.json の "draft": true の宿は作らない（感想がまだの宿など）。
文章は本人の言葉をそのまま入れる。見出しだけは読みやすく分けるために付ける。料金は書かない（12/14 本人）。
"""
import html
import json
import os
import re
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://shop.maple-me.com"
SITE_NAME = "ママのお気に入りリスト"
GA_ID = "G-X958NDYGHH"
RAKUTEN_RE = re.compile(r"travel\.rakuten\.co\.jp", re.I)
YAHOO_RE = re.compile(r"travel\.yahoo\.co\.jp", re.I)

e = lambda s: html.escape(str(s or ""), quote=True)


def para(text):
    """空行で段落、改行は <br>。"""
    out = []
    for block in re.split(r"\n\s*\n", (text or "").strip()):
        if block.strip():
            out.append("<p>" + "<br>".join(e(l) for l in block.split("\n")) + "</p>")
    return "\n".join(out)


def ymd(s):
    return s.replace("-", "/") if s else ""


def abs_url(u):
    return u if re.match(r"^https?://", u or "") else SITE + (u or "")


def photo_src(p):
    return p["src"] if isinstance(p, dict) else p


def booking_buttons(links, big=True):
    links = links or {}
    btns = []
    r = links.get("rakuten") or ""
    y = links.get("yahoo") or ""
    o = links.get("own") or ""
    if r:
        btns.append(("rakuten", r, "楽天トラベルで空室を見る"))
    if y:
        btns.append(("yahoo", y, "Yahoo!トラベルで空室を見る"))
    if o:
        btns.append(("own", o, "公式サイトを見る"))
    if not btns:
        return ""
    cls = "book" + ("" if big else " book-sm")
    # NAINS（バリューコマース）のリンクは表示計測用の1×1画像も一緒に置く（MyLinkのコードどおり）
    pix = ""
    m = re.search(r"valuecommerce\.com/servlet/referral\?sid=(\d+)&pid=(\d+)", y)
    if m:
        pix = ('<img src="https://ad.jp.ap.valuecommerce.com/servlet/gifbanner?sid=%s&amp;pid=%s" '
               'width="1" height="1" alt="" style="position:absolute;width:1px;height:1px;opacity:0">') % m.groups()
    return '<div class="%s">%s%s</div>' % (cls, "".join(
        '<a class="%s" href="%s" target="_blank" rel="noopener sponsored">%s</a>' % (c, e(u), e(t)) for c, u, t in btns), pix)


def figure(p, eager=False):
    if isinstance(p, str):
        p = {"src": p, "cap": ""}
    cap = '<figcaption>%s</figcaption>' % e(p.get("cap")) if p.get("cap") else ""
    load = "eager" if eager else "lazy"
    if p["src"].endswith(".mp4"):
        # 動画（音なし）。poster があれば最初に表示
        poster = ' poster="%s"' % e(p["poster"]) if p.get("poster") else ""
        return ('<figure class="ph"><video src="%s"%s controls muted playsinline preload="metadata" '
                'aria-label="%s"></video>%s</figure>') % (e(p["src"]), poster, e(p.get("cap") or ""), cap)
    # 楽天トラベルの写真が消えて読めない時は枠ごと外す
    return ('<figure class="ph"><img src="%s" alt="%s" loading="%s" decoding="async" referrerpolicy="no-referrer" '
            'onerror="this.parentNode.remove()">%s</figure>') % (e(p["src"]), e(p.get("cap") or ""), load, cap)


STYLE = """
  :root {
    --bg: #fff8f1; --card: #ffffff; --accent: #e8573d; --accent-soft: #fde7df;
    --text: #3b2f2a; --muted: #8a7a72; --line: #f1e3d8; --radius: 16px;
    --shadow: 0 2px 10px rgba(120, 70, 40, 0.08);
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; }
  body {
    background: var(--bg); color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Hiragino Maru Gothic ProN", "Hiragino Sans", "Noto Sans JP", "Yu Gothic", sans-serif;
    font-size: 15px; line-height: 1.8; -webkit-text-size-adjust: 100%;
  }
  a { color: inherit; }
  .wrap { max-width: 720px; margin: 0 auto; padding: 0 14px; }

  /* ===== 上のバー（サイト名とメニュー） ===== */
  .topbar { display: flex; align-items: center; min-height: 52px; padding-right: 60px; }
  .topbar a.site { font-weight: 800; font-size: 15px; text-decoration: none; letter-spacing: .03em; }
  .menu-btn {
    position: fixed; top: 4px; right: max(10px, calc(50% - 350px)); z-index: 30;
    display: inline-flex; flex-direction: column; align-items: center; justify-content: center; gap: 1px;
    width: 50px; height: 44px; border-radius: 14px; padding: 0; cursor: pointer;
    background: var(--accent-soft); border: 1px solid #f6cfc2; box-shadow: var(--shadow);
    color: var(--accent); line-height: 1;
  }
  .menu-btn .mi { font-size: 18px; font-weight: 800; }
  .menu-btn .ml { font-size: 10px; font-weight: 800; letter-spacing: 0.02em; }
  .menu-btn[aria-expanded="true"] { background: var(--accent); color: #fff; }
  .menu-panel {
    position: fixed; top: 54px; right: max(10px, calc(50% - 350px)); z-index: 30; min-width: 190px; text-align: left;
    background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); box-shadow: 0 6px 20px rgba(120,70,40,.18);
    padding: 6px; line-height: 1.5;
  }
  .menu-panel a { display: block; padding: 10px 12px; border-radius: 10px; text-decoration: none; font-size: 14px; font-weight: 700; }
  .menu-panel a[aria-current="page"] { background: var(--accent-soft); color: var(--accent); }

  .crumbs { font-size: 12px; color: var(--muted); margin: 2px 0 8px; line-height: 1.5; }
  .crumbs a { text-decoration: none; }
  .pr-note { display: inline-block; font-size: 11px; color: #666; background: #f3ede8; border-radius: 6px; padding: 2px 8px; margin: 0 0 8px; }

  /* ===== 記事 ===== */
  article h1 { font-size: 21px; line-height: 1.45; margin: 4px 0 8px; }
  .byline { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--muted); margin-bottom: 12px; }
  .byline .av { width: 24px; height: 24px; border-radius: 50%; background: var(--accent-soft) url(/icon-192.png?v=3) center/cover; flex: 0 0 auto; }
  .ph { margin: 14px 0; }
  .ph img, .ph video { width: 100%; height: auto; display: block; border-radius: var(--radius); background: var(--accent-soft); }
  .ph figcaption { font-size: 12px; color: var(--muted); text-align: center; margin-top: 4px; line-height: 1.5; }
  .facts { width: 100%; border-collapse: separate; border-spacing: 0; background: var(--card); border-radius: 12px; overflow: hidden; box-shadow: var(--shadow); margin: 14px 0; font-size: 14px; line-height: 1.5; }
  .facts th { width: 34%; text-align: left; background: var(--accent-soft); padding: 10px 12px; font-weight: 700; border-bottom: 1px solid #fff; }
  .facts td { padding: 10px 12px; border-bottom: 1px solid var(--line); }
  .facts tr:last-child th, .facts tr:last-child td { border-bottom: 0; }
  .points { display: flex; flex-wrap: wrap; gap: 6px; list-style: none; margin: 12px 0; padding: 0; line-height: 1.5; }
  .points li { font-size: 12px; font-weight: 700; color: var(--accent); background: var(--accent-soft); border-radius: 999px; padding: 3px 10px; }
  article h2 { font-size: 18px; line-height: 1.45; margin: 30px 0 10px; padding: 2px 0 2px 10px; border-left: 5px solid var(--accent); }
  article p { margin: 0 0 14px; }
  .book { display: flex; flex-direction: column; gap: 8px; margin: 16px 0; }
  .book a { display: flex; align-items: center; justify-content: center; min-height: 50px; border-radius: 999px; text-decoration: none; font-weight: 800; font-size: 15px; color: #fff; line-height: 1.3; }
  .book a.rakuten { background: #bf0000; }
  .book a.yahoo { background: #ff0033; }
  .book a.own { background: var(--accent); }
  .book a:active { opacity: .85; }
  .note { font-size: 12px; color: var(--muted); }

  /* ===== 一覧 ===== */
  .page-head { text-align: center; padding: 4px 0 6px; }
  .page-head h1 { font-size: 21px; margin: 0 0 2px; }
  .page-head .sub { font-size: 13px; color: var(--muted); margin: 0 0 6px; }
  .posts { display: grid; gap: 14px; grid-template-columns: 1fr; padding: 8px 0 24px; }
  @media (min-width: 640px) { .posts { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  .post { display: flex; flex-direction: column; background: var(--card); border-radius: var(--radius); box-shadow: var(--shadow); overflow: hidden; text-decoration: none; }
  .post .thumb { aspect-ratio: 4 / 3; background: var(--accent-soft); overflow: hidden; }
  .post .thumb img { width: 100%; height: 100%; object-fit: cover; object-position: 50% 65%; display: block; }
  .post .pb { padding: 12px 14px 14px; line-height: 1.55; }
  .post .tags { display: flex; gap: 6px; flex-wrap: wrap; font-size: 12px; margin-bottom: 6px; }
  .post .tags span { font-weight: 800; padding: 1px 10px; border-radius: 999px; }
  .post .tags .area { background: var(--accent); color: #fff; }
  .post .tags .type { background: var(--accent-soft); color: var(--accent); }
  .post h2 { font-size: 16px; margin: 0 0 6px; line-height: 1.45; }
  .post p { font-size: 13px; color: var(--muted); margin: 0 0 8px; }
  .post .more { font-size: 13px; font-weight: 800; color: var(--accent); }
  .related h2 { margin-top: 34px; }

  footer { text-align: center; color: var(--muted); font-size: 11px; padding: 18px 12px 28px; line-height: 1.6; }
"""

MENU_JS = """
(function () {
  var mb = document.getElementById("menuBtn"), mp = document.getElementById("menuPanel");
  mb.addEventListener("click", function (ev) {
    ev.stopPropagation();
    var open = mp.hidden; mp.hidden = !open;
    mb.setAttribute("aria-expanded", open ? "true" : "false");
  });
  document.addEventListener("click", function (ev) {
    if (!mp.hidden && !mp.contains(ev.target)) { mp.hidden = true; mb.setAttribute("aria-expanded", "false"); }
  });
})();
"""


def head(title, desc, url, image, og_type="website", extra=""):
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta name="theme-color" content="#fff8f1">
<link rel="icon" href="/favicon.ico?v=3" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png?v=3">
<link rel="apple-touch-icon" href="/apple-touch-icon.png?v=3">
<link rel="manifest" href="/site.webmanifest?v=3">
<link rel="canonical" href="{e(url)}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{e(image)}">
<meta property="og:locale" content="ja_JP">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(desc)}">
<meta name="twitter:image" content="{e(image)}">
{extra}<style>{STYLE}</style>
<!-- Google アナリティクス（GA4）: 予約サイトへのクリックは shop_click（link_area=stay） -->
<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
  gtag('config', '{GA_ID}');
  document.addEventListener('click', function (ev) {{
    var a = ev.target && ev.target.closest ? ev.target.closest('a[href]') : null;
    if (!a || !/^https?:/i.test(a.href) || a.hostname === location.hostname) return;
    var art = document.querySelector('article[data-slug]');
    gtag('event', 'shop_click', {{
      shop: String(a.className || 'other').split(' ')[0],
      link_area: 'stay',
      item_no: art ? art.getAttribute('data-slug') : '',
      item_name: (art ? art.getAttribute('data-name') : (a.textContent || '')).slice(0, 90),
      link_domain: a.hostname
    }});
  }}, true);
</script>
</head>
<body>
<div class="wrap topbar">
  <a class="site" href="/">{SITE_NAME}</a>
  <button type="button" class="menu-btn" id="menuBtn" aria-label="メニュー" aria-expanded="false" aria-controls="menuPanel"><span class="mi" aria-hidden="true">≡</span><span class="ml">メニュー</span></button>
  <nav class="menu-panel" id="menuPanel" aria-label="メニュー" hidden>
    <a href="/">おすすめ商品</a>
    <a href="/travel.html">旅行・習い事</a>
    <a href="/stay.html" aria-current="page">泊まった宿</a>
  </nav>
</div>
"""


FOOT = """<footer>※ 当ページはアフィリエイトリンク（楽天トラベル等）を含みます。料金や空室は各予約サイトでご確認ください。<br>当サイトはアクセス解析のため Google アナリティクス（Cookie を使用）を利用しています。</footer>
<script>""" + MENU_JS + """</script>
</body>
</html>
"""


def post_card(s):
    img = photo_src((s.get("photos") or [""])[0])
    return f"""  <a class="post" href="/stay/{e(s['slug'])}/">
    <div class="thumb"><img src="{e(img)}" alt="{e(s['name'])}" loading="lazy" decoding="async" referrerpolicy="no-referrer"></div>
    <div class="pb">
      <div class="tags"><span class="area">{e(s.get('area'))}</span><span class="type">{e(s.get('type'))}</span></div>
      <h2>{e(s['name'])}</h2>
      <p>{e(s.get('summary'))}</p>
      <span class="more">記事を読む →</span>
    </div>
  </a>
"""


def build_article(s, others):
    url = f"{SITE}/stay/{s['slug']}/"
    first = (s.get("photos") or [""])[0]
    image = abs_url(photo_src(first))
    desc = s.get("summary") or s["name"]
    ld = {
        "@context": "https://schema.org", "@type": "BlogPosting",
        "headline": s["title"], "image": [image], "author": {"@type": "Person", "name": "たんちゃん"},
        "datePublished": s.get("published"), "dateModified": s.get("updated") or s.get("published"),
        "mainEntityOfPage": url, "publisher": {"@type": "Organization", "name": SITE_NAME},
    }
    extra = '<script type="application/ld+json">%s</script>\n' % json.dumps(ld, ensure_ascii=False)
    out = [head(f"{s['title']}｜{SITE_NAME}", desc, url, image, "article", extra)]
    out.append('<main class="wrap">')
    out.append(f'<div class="crumbs"><a href="/">ホーム</a> › <a href="/stay.html">泊まった宿</a> › {e(s.get("area"))} › {e(s["name"])}</div>')
    out.append('<span class="pr-note">この記事はアフィリエイト広告を含みます</span>')
    out.append(f'<article data-slug="{e(s["slug"])}" data-name="{e(s["name"])}">')
    out.append(f'<h1>{e(s["title"])}</h1>')
    dates = "公開 " + ymd(s.get("published"))
    if s.get("updated") and s.get("updated") != s.get("published"):
        dates += " ・ 更新 " + ymd(s["updated"])
    out.append(f'<div class="byline"><span class="av"></span>たんちゃん ・ {dates}</div>')

    secs = s.get("sections") or []
    # 1つ目（見出しなし）の写真を一番上に大きく
    if secs and not secs[0].get("heading"):
        for i, p in enumerate(secs[0].get("photos") or []):
            out.append(figure(p, eager=(i == 0)))
    rows = [("宿の名前", s["name"]), ("場所", s.get("place") or s.get("area")), ("宿の種類", s.get("type")),
            ("泊まった時期", s.get("visited")), ("一緒に行った人", s.get("with")), ("お部屋のお風呂", s.get("room_bath"))]
    out.append('<table class="facts">' + "".join(
        f"<tr><th>{e(k)}</th><td>{e(v)}</td></tr>" for k, v in rows if v) + "</table>")
    out.append(booking_buttons(s.get("links")))
    if s.get("points"):
        out.append('<ul class="points">' + "".join(f"<li>{e(p)}</li>" for p in s["points"]) + "</ul>")

    for i, sec in enumerate(secs):
        if sec.get("heading"):
            out.append(f'<h2>{e(sec["heading"])}</h2>')
        out.append(para(sec.get("text")))
        if i > 0 or sec.get("heading"):
            for p in sec.get("photos") or []:
                out.append(figure(p))
    out.append(booking_buttons(s.get("links")))
    out.append('<p class="note">※ 料金・プラン・空室は時期で変わるので、最新情報は予約サイトで確認してください。楽天トラベルの写真はイメージです。</p>')
    out.append("</article>")

    if others:
        out.append('<section class="related"><h2>ほかの泊まった宿</h2><div class="posts">')
        out.extend(post_card(o) for o in others[:4])
        out.append("</div></section>")
    out.append("</main>")
    out.append(FOOT)
    return "\n".join(out)


def build_list(stays):
    url = f"{SITE}/stay.html"
    desc = "たんちゃんが家族で実際に泊まった旅館・ホテルの感想ブログです。"
    out = [head(f"泊まった宿｜{SITE_NAME}", desc, url, f"{SITE}/ogp.png?v=4")]
    out.append('<main class="wrap">')
    out.append('<div class="page-head"><h1>たんちゃんが泊まった宿</h1>'
               '<p class="sub">実際に行って良かった旅館・ホテルの感想をまとめています</p>'
               '<span class="pr-note">PR｜このページは広告（アフィリエイト）を含みます</span></div>')
    out.append('<div class="posts">')
    out.extend(post_card(s) for s in stays)
    out.append("</div></main>")
    out.append(FOOT)
    return "\n".join(out)


def main():
    stays = json.load(open(os.path.join(ROOT, "stays.json"), encoding="utf-8"))
    live = [s for s in stays if not s.get("draft") and s.get("slug") and s.get("title")]
    live.sort(key=lambda s: s.get("published") or "", reverse=True)
    for s in live:
        d = os.path.join(ROOT, "stay", s["slug"])
        os.makedirs(d, exist_ok=True)
        others = [o for o in live if o is not s]
        others.sort(key=lambda o: o.get("area") != s.get("area"))  # 同じ県を先に
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(build_article(s, others))
    # 下書きに戻した宿の記事は消す
    for s in stays:
        if s.get("draft") and s.get("slug"):
            d = os.path.join(ROOT, "stay", s["slug"])
            if os.path.isdir(d):
                shutil.rmtree(d)
    with open(os.path.join(ROOT, "stay.html"), "w", encoding="utf-8") as f:
        f.write(build_list(live))
    with open(os.path.join(ROOT, "stay", "index.html"), "w", encoding="utf-8") as f:
        f.write('<!DOCTYPE html><meta charset="UTF-8"><title>泊まった宿</title>'
                '<link rel="canonical" href="https://shop.maple-me.com/stay.html">'
                '<meta http-equiv="refresh" content="0; url=/stay.html"><a href="/stay.html">泊まった宿へ</a>\n')
    print("built:", [s["slug"] for s in live])


if __name__ == "__main__":
    main()
