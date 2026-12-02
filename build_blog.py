#!/usr/bin/env python3
"""Static blog generator for quantamly.com — no dependencies.

    python3 build_blog.py            # build the live site (drafts excluded)
    python3 build_blog.py --drafts   # local preview incl. drafts (DON'T commit this output)

Reads   content/blog/<category>/<slug>.md   (frontmatter + Markdown)
Writes  blog/**  (fully regenerated — never hand-edit), blog/feed.xml, sitemap.xml
Syncs   the <nav class="nav-links"> block into every root *.html page, and the
        <!-- BLOG:LATEST --> strip on index.html.

Frontmatter keys
  title*, date* (YYYY-MM-DD), summary*        title_en, summary_en   (EN toggle; falls back to VI)
  tags: [nam-gioi, phu-nu, ...]                source: facebook | vov | original
  external: <url>  + publisher: VOV World      → card links out, no page is generated
  series: <key> + series_order: <n>            draft: true      cover: /img/blog/x.jpg
"""
import html, json, math, re, shutil, sys, unicodedata
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content" / "blog"
OUT = ROOT / "blog"
SITE = "https://quantamly.com"
DRAFTS = "--drafts" in sys.argv

# ----------------------------------------------------------------- taxonomy
# Order = display order. Promote a tag to a category by adding it here and
# moving its posts into content/blog/<slug>/ (see blog_plan.md §6).
CATEGORIES = {
    "adhd":       dict(vi="ADHD & Chú ý", en="ADHD & Attention", color="#2E6A4C",
                       intro_vi="Hiểu đúng về ADHD ở trẻ em và người lớn: vì sao biết việc mà không bắt đầu nổi, cách khởi động – giữ nhịp – chuyển việc (Start – Stay – Switch), và cách thiết kế môi trường để não làm việc thuận hơn.",
                       intro_en="Understanding ADHD in children and adults: why knowing what to do isn't enough, how to Start – Stay – Switch, and how to shape your environment so your brain can work with you."),
    "giac-ngu":   dict(vi="Giấc ngủ", en="Sleep", color="#574C86",
                       intro_vi="Cơ chế của giấc ngủ, vì sao ta mất ngủ, và những thay đổi nhỏ có cơ sở khoa học — từ vệ sinh giấc ngủ đến liệu pháp nhận thức hành vi cho mất ngủ (CBT-I).",
                       intro_en="How sleep works, why we lose it, and small evidence-based changes — from sleep hygiene to cognitive behavioral therapy for insomnia (CBT-I)."),
    "cang-thang": dict(vi="Căng thẳng & Cảm xúc", en="Stress & Emotions", color="#B07D2B",
                       intro_vi="Căng thẳng, kiệt sức, và những bẫy tư duy khiến cảm xúc cuốn ta đi — cùng các kỹ năng điều hòa dựa trên CBT và ACT.",
                       intro_en="Stress, burnout, and the thinking traps that sweep our emotions along — with regulation skills drawn from CBT and ACT."),
    "tram-cam":   dict(vi="Trầm cảm & Phục hồi", en="Depression & Recovery", color="#345F86",
                       intro_vi="Nhận biết trầm cảm ở bản thân và người bên cạnh, con đường phục hồi, và Kích hoạt Hành vi (Behavioral Activation) — liệu pháp Quân triển khai tại Dự án Đẹp.",
                       intro_en="Recognising depression in yourself and others, the road to recovery, and Behavioral Activation — the therapy Mr. Quan implemented through the DEP Project."),
    "gia-dinh":   dict(vi="Gia đình & Con cái", en="Family & Parenting", color="#A85A44",
                       intro_vi="Thấu hiểu để đồng hành cùng con: lắng nghe, kỷ luật không la mắng, các giai đoạn chuyển cấp, và sức khỏe tinh thần của cả gia đình.",
                       intro_en="Understanding your child to walk alongside them: listening, discipline without yelling, school transitions, and the whole family's mental health."),
    "quan-he":    dict(vi="Các mối quan hệ", en="Relationships", color="#8E4F63",
                       intro_vi="Tình yêu, hôn nhân, tình bạn — và những điều ta khó nói ra trong các mối quan hệ gần gũi nhất.",
                       intro_en="Love, marriage, friendship — and the things that are hardest to say in our closest relationships."),
    "song-khoe":  dict(vi="Sống khỏe", en="Wellness & Habits", color="#5E7A3A",
                       intro_vi="Thói quen, sự tập trung, vận động và dinh dưỡng — những nền tảng nhỏ hằng ngày cho sức khỏe tinh thần.",
                       intro_en="Habits, focus, movement and nutrition — the small daily foundations of mental health."),
    "tham-van":   dict(vi="Hiểu về Tham vấn", en="Understanding Therapy", color="#2F4C68",
                       intro_vi="Tham vấn tâm lý là gì, buổi đầu tiên diễn ra thế nào, và làm sao để biết người hỗ trợ trước mặt bạn có đủ chuyên môn.",
                       intro_en="What counseling is, what happens in a first session, and how to tell whether the person helping you is properly qualified."),
}
TAGS = {
    "nam-gioi":    ("Nam giới", "Men"),
    "phu-nu":      ("Phụ nữ", "Women"),
    "phu-huynh":   ("Phụ huynh", "Parents"),
    "noi-lam-viec":("Nơi làm việc", "Workplace"),
    "sinh-vien":   ("Sinh viên", "Students"),
}
SERIES = {
    "start-stay-switch": ("Start – Stay – Switch", "Start – Stay – Switch"),
}
# Static pages for sitemap.xml: (path, priority)
STATIC_PAGES = [("", "1.0"), ("about.html", "0.8"), ("approach.html", "0.8"), ("services.html", "0.8"),
                ("testimonials.html", "0.7"), ("press.html", "0.7")]
STATIC_LASTMOD = "2026-10-01"

# ----------------------------------------------------------------- helpers
esc = lambda s: html.escape(str(s), quote=True)

def bi(tag, vi, en=None, cls="", extra=""):
    """Element with data-vi / data-en, rendered in VI by default (app.js swaps)."""
    en = vi if en is None else en
    c = f' class="{cls}"' if cls else ""
    return f'<{tag}{c}{extra} data-vi="{esc(vi)}" data-en="{esc(en)}">{html.escape(vi, quote=False)}</{tag}>'

def slugify(s):
    s = s.replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

def fmt_date(d, month_only=False):
    if month_only:
        return d.strftime("%m/%Y"), d.strftime("%b %Y")
    return d.strftime("%d/%m/%Y"), d.strftime("%b %-d, %Y")

# ----------------------------------------------------------------- frontmatter + markdown
def parse_frontmatter(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if not m:
        raise ValueError("missing frontmatter")
    meta = {}
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        k, _, v = line.partition(":")
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            v = [x.strip().strip("\"'") for x in v[1:-1].split(",") if x.strip()]
        elif len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        elif v.lower() in ("true", "false"):
            v = v.lower() == "true"
        meta[k.strip()] = v
    return meta, m.group(2)

def md_inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", r'<img src="\2" alt="\1" loading="lazy">', s)
    def link(m):
        url = m.group(2)
        ext = url.startswith("http") and not url.startswith(SITE)
        attrs = ' target="_blank" rel="noopener noreferrer"' if ext else ""
        return f'<a href="{url}"{attrs}>{m.group(1)}</a>'
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?!\w)", r"<em>\1</em>", s)
    return s

def md_to_html(text):
    """Small Markdown subset: ## / ### headings, paragraphs, - and 1. lists,
    > quotes, --- rules, **bold**, *italic*, `code`, [links](), ![images]()."""
    out, para, lst, quote, toc = [], [], None, [], []
    def flush():
        nonlocal lst
        if para:
            out.append("<p>" + md_inline(" ".join(para)) + "</p>"); para.clear()
        if lst:
            tag, items = lst
            out.append(f"<{tag}>" + "".join(f"<li>{md_inline(i)}</li>" for i in items) + f"</{tag}>"); lst = None
        if quote:
            out.append("<blockquote><p>" + md_inline(" ".join(quote)) + "</p></blockquote>"); quote.clear()
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            flush(); continue
        h = re.match(r"^(#{1,3})\s+(.*)$", line)
        ul = re.match(r"^\s*[-*]\s+(.*)$", line)
        ol = re.match(r"^\s*\d+[.)]\s+(.*)$", line)
        if h:
            flush()
            level = max(2, len(h.group(1)))
            hid = slugify(h.group(2))
            if level == 2: toc.append((hid, h.group(2)))
            out.append(f'<h{level} id="{hid}">{md_inline(h.group(2))}</h{level}>')
        elif re.match(r"^-{3,}$", line.strip()):
            flush(); out.append("<hr>")
        elif line.startswith(">"):
            if para or lst: flush()
            quote.append(line.lstrip("> ").strip())
        elif ul or ol:
            tag = "ul" if ul else "ol"
            if para or quote: flush()
            if lst and lst[0] != tag: flush()
            if not lst: lst = (tag, [])
            lst[1].append((ul or ol).group(1))
        elif lst and raw.startswith(("  ", "\t")):
            lst[1][-1] += " " + line.strip()          # list-item continuation
        else:
            if lst or quote: flush()
            para.append(line.strip())
    flush()
    return "\n".join(out), toc

# ----------------------------------------------------------------- load posts
def load_posts():
    posts = []
    for f in sorted(CONTENT.glob("*/*.md")):
        cat = f.parent.name
        if cat not in CATEGORIES:
            sys.exit(f"✗ {f.relative_to(ROOT)}: unknown category folder '{cat}'")
        meta, body = parse_frontmatter(f.read_text(encoding="utf-8"))
        for k in ("title", "date", "summary"):
            if not meta.get(k):
                sys.exit(f"✗ {f.relative_to(ROOT)}: missing '{k}'")
        if meta.get("draft") and not DRAFTS:
            continue
        tags = meta.get("tags") or []
        if isinstance(tags, str): tags = [tags]
        for t in tags:
            if t not in TAGS:
                sys.exit(f"✗ {f.relative_to(ROOT)}: unknown tag '{t}' (add it to TAGS)")
        p = dict(meta)
        p.update(slug=f.stem, cat=cat, tags=tags, src=f,
                 date=datetime.strptime(meta["date"], "%Y-%m-%d").date(),
                 external=meta.get("external") or None, draft=bool(meta.get("draft")))
        p["title_en"] = meta.get("title_en") or meta["title"]
        p["summary_en"] = meta.get("summary_en") or meta["summary"]
        if p["external"]:
            p["url"] = p["external"]
        else:
            p["url"] = f"/blog/{cat}/{p['slug']}/"
            p["html"], p["toc"] = md_to_html(body)
            words = len(re.findall(r"\w+", body))
            p["minutes"] = max(1, math.ceil(words / 220))
        posts.append(p)
    posts.sort(key=lambda p: p["date"], reverse=True)
    return posts

# ----------------------------------------------------------------- shared chrome
MARK = '<svg class="mark" viewBox="0 0 61 55" aria-hidden="true"><path class="m1" d="M48.05,30.11c0,13.27-10.75,24.03-24.02,24.03S0,43.38,0,30.11,10.75,6.09,24.03,6.09c3.17,0,6.2.61,8.97,1.73-5.75,10.8,3.44,23.31,15.03,21.57,0,.24.01.49.01.73Z"/><path class="m2" d="M60.8,14.76c0,7.48-5.55,13.65-12.76,14.63-.29-9.78-6.42-18.1-15.03-21.57,2.48-4.65,7.39-7.82,13.03-7.82,8.16,0,14.77,6.61,14.77,14.76Z"/></svg>'

NAV_ITEMS = [("about.html", "Giới thiệu", "About"), ("approach.html", "Phương pháp", "My Approach"),
             ("services.html", "Dịch vụ", "Services"), ("testimonials.html", "Cảm nhận", "Testimonials"),
             ("blog/", "Bài viết", "Articles"), ("press.html", "Truyền thông &amp; Nghiên cứu", "Press &amp; Research")]

def nav_html(p, active):
    """p = link prefix ('' for root pages, '/' for blog pages)."""
    lines = ['<nav class="nav-links" id="navLinks">']
    for href, vi, en in NAV_ITEMS:
        on = ' class="active" aria-current="page"' if href == active else ""
        a = f'<a href="{p}{href}"{on} data-vi="{vi}" data-en="{en}">{vi}</a>'
        if href == "blog/":
            subs = "".join(f'<a href="{p}blog/{k}/" data-vi="{esc(c["vi"])}" data-en="{esc(c["en"])}">{c["vi"]}</a>'
                           for k, c in CATEGORIES.items())
            a = f'<div class="nav-drop nav-blog">{a}<div class="subm">{subs}</div></div>'
        lines.append("      " + a)
    lines.append(f'      <a href="{p}index.html#contact" class="mob-contact" data-vi="Liên hệ" data-en="Contact me">Liên hệ</a>')
    lines.append("    </nav>")
    return "\n".join(lines)

def page(title, desc, path, body, og_type="website", extra_head="", og_image=None, noindex=False):
    url = SITE + path
    img = og_image or f"{SITE}/og-cover.jpg"
    robots = '<meta name="robots" content="noindex" />\n' if noindex else ""
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}" />
{robots}<link rel="canonical" href="{url}" />
<meta property="og:type" content="{og_type}" />
<meta property="og:site_name" content="ThS. Vũ Anh Quân" />
<meta property="og:locale" content="vi_VN" />
<meta property="og:title" content="{esc(title)}" />
<meta property="og:description" content="{esc(desc)}" />
<meta property="og:url" content="{url}" />
<meta property="og:image" content="{img}" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:image" content="{img}" />
<meta name="twitter:title" content="{esc(title)}" />
<meta name="twitter:description" content="{esc(desc)}" />
<link rel="alternate" type="application/rss+xml" title="Bài viết · ThS. Vũ Anh Quân" href="/blog/feed.xml" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,400;0,500;0,600;1,400;1,500&family=Platypi:ital,wght@0,400;0,500;0,600;0,700;1,400;1,500;1,600;1,700&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet" />
<link rel="stylesheet" href="/style.css" />
<script src="/app.js" defer></script>
{extra_head}</head>
<body>
<header class="nav">
  <div class="nav-inner">
    <a href="/" class="brand" aria-label="ThS. Vũ Anh Quân">
      {MARK}
      <span data-vi="ThS. Vũ Anh Quân" data-en="Quan Anh Vu, MSW">ThS. Vũ Anh Quân</span>
    </a>
    {nav_html('/', 'blog/')}
    <div class="lang" role="group" aria-label="Language">
      <button data-lang="vi" class="active">VI</button>
      <button data-lang="en">EN</button>
    </div>
    <a href="/index.html#contact" class="nav-cta" data-vi="Liên hệ" data-en="Contact me">Liên hệ</a>
    <button class="nav-toggle" id="navToggle" aria-label="Menu"><span></span><span></span><span></span></button>
  </div>
</header>

{body}

<footer class="ft">
  <div class="brand" style="display:flex;align-items:center;gap:11px">
    {MARK}
    <span data-vi="ThS. Vũ Anh Quân" data-en="Quan Anh Vu, MSW">ThS. Vũ Anh Quân</span>
  </div>
  <div class="fsoc">
    <a href="/blog/feed.xml">RSS</a>
    <a href="https://www.linkedin.com/in/quandennisvu/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
    <a href="https://www.facebook.com/quantamly92/" target="_blank" rel="noopener noreferrer">Facebook</a>
  </div>
  <p class="cp" data-vi="© 2026 Vũ Anh Quân · Tham vấn, Đào tạo &amp; Tư vấn Chiến lược" data-en="© 2026 Quan Anh Vu · Counseling, Training &amp; Strategic Consulting">© 2026 Vũ Anh Quân · Tham vấn, Đào tạo &amp; Tư vấn Chiến lược</p>
</footer>
</body>
</html>
"""

# ----------------------------------------------------------------- components
def card(p, prefix="/", big=False):
    c = CATEGORIES[p["cat"]]
    vi_d, en_d = fmt_date(p["date"], month_only=bool(p["external"]))
    ext = bool(p["external"])
    href = p["url"] if ext else prefix.rstrip("/") + p["url"]
    tgt = ' target="_blank" rel="noopener noreferrer"' if ext else ""
    src = f'<span class="src">{esc(p.get("publisher", ""))}</span><span class="dot"></span>' if ext else ""
    draft = '<span class="draft-badge">Bản nháp</span>' if p["draft"] else ""
    more = (bi("a", f"Đọc trên {p.get('publisher', 'nguồn')} ↗", f"Read on {p.get('publisher', 'source')} ↗", "more", f' href="{href}"{tgt}')
            if ext else bi("a", "Đọc bài →", "Read →", "more", f' href="{href}"'))
    return f"""<article class="post-card{' big' if big else ''}" style="--cat:{c['color']}">
  <p class="meta">{draft}<a class="cat" href="{prefix}blog/{p['cat']}/" data-vi="{esc(c['vi'])}" data-en="{esc(c['en'])}">{c['vi']}</a><span class="dot"></span>{src}{bi('span', vi_d, en_d)}</p>
  <h3><a href="{href}"{tgt} data-vi="{esc(p['title'])}" data-en="{esc(p['title_en'])}">{esc(p['title'])}</a></h3>
  {bi('p', p['summary'], p['summary_en'], 'sum')}
  {more}
</article>"""

def chips(posts, active=None):
    counts = {k: sum(1 for p in posts if p["cat"] == k) for k in CATEGORIES}
    items = [f'<a href="/blog/" class="chip{" on" if active is None else ""}" data-vi="Tất cả" data-en="All">Tất cả</a>']
    for k, c in CATEGORIES.items():
        on = " on" if k == active else ""
        items.append(f'<a href="/blog/{k}/" class="chip{on}" style="--cat:{c["color"]}"><span data-vi="{esc(c["vi"])}" data-en="{esc(c["en"])}">{c["vi"]}</span><b>{counts[k]}</b></a>')
    return '<nav class="chips" aria-label="Chủ đề">' + "".join(items) + "</nav>"

def grid(posts):
    return '<div class="post-grid">' + "\n".join(card(p) for p in posts) + "</div>"

CTA = f"""<section class="blog-cta">
  <div class="wrap">
    {bi('p', 'Cần trao đổi trực tiếp?', 'Want to talk it through?', 'eyebrow')}
    {bi('h2', 'Bài viết chỉ là điểm bắt đầu.', 'An article is only a starting point.', 'h2')}
    {bi('p', 'Nếu bạn nhận ra mình hoặc người thân trong những điều trên, một buổi tham vấn có thể giúp làm rõ bước tiếp theo.', 'If you recognise yourself or someone close in these pages, a counseling session can help clarify the next step.', 'lead')}
    <a class="btn-cta" href="/index.html#contact" data-vi="Đặt lịch tham vấn" data-en="Book a session">Đặt lịch tham vấn</a>
  </div>
</section>"""

def head_block(eyebrow, title, lead, color=None, h="h1"):
    style = f' style="--cat:{color}"' if color else ""
    cls = "blog-head cat-band" if color else "blog-head"
    return f"""<section class="{cls}"{style}>
  <div class="wrap">
    {bi('p', *eyebrow, cls='eyebrow')}
    {bi(h, *title, cls='h2 blog-title')}
    {bi('p', *lead, cls='lead')}
  </div>
</section>"""

# ----------------------------------------------------------------- pages
def build_hub(posts):
    internal = [p for p in posts if not p["external"]]
    external = [p for p in posts if p["external"]]
    parts = [head_block(("Bài viết", "Articles"),
                        ("Viết về sức khỏe tinh thần", "Writing on mental health"),
                        ("Kiến thức tâm lý dễ hiểu, có cơ sở khoa học — về ADHD, giấc ngủ, căng thẳng, trầm cảm, gia đình và các mối quan hệ — từ phòng tham vấn và các buổi chia sẻ của ThS. Quân.",
                         "Plain-language, evidence-based psychology — on ADHD, sleep, stress, depression, family and relationships — drawn from Mr. Quan's counseling room and talks.")),
             f'<section class="sec blog-body"><div class="wrap">{chips(posts)}']
    if internal:
        parts.append('<div class="featured">' + card(internal[0], big=True) + "</div>")
        rest = internal[1:13]
        if rest:
            parts.append(bi("h2", "Bài mới", "Latest", "blog-sub") + grid(rest))
    for key, (vi, en) in SERIES.items():
        sp = sorted([p for p in internal if p.get("series") == key], key=lambda p: int(p.get("series_order", 0)))
        if sp:
            parts.append(bi("h2", f"Chuỗi bài: {vi}", f"Series: {en}", "blog-sub") + grid(sp))
    if external:
        parts.append(bi("h2", "Đăng trên báo", "Published elsewhere", "blog-sub") +
                     bi("p", "Các bài ThS. Quân viết cho chuyên mục “Doctor at Home” của VOV World (Đài Tiếng nói Việt Nam). Tóm tắt do trang này biên soạn; bản quyền nội dung gốc thuộc đơn vị đăng tải.",
                        "Pieces Mr. Quan wrote for VOV World's “Doctor at Home” column (Voice of Vietnam). Summaries written for this site; original content © the publisher.", "blog-note") +
                     grid(external))
    parts.append("</div></section>")
    parts.append(CTA)
    write(OUT / "index.html", page("Bài viết · ThS. Vũ Anh Quân",
          "Bài viết về sức khỏe tinh thần của ThS. Vũ Anh Quân: ADHD, giấc ngủ, căng thẳng, trầm cảm, gia đình, các mối quan hệ và hiểu về tham vấn tâm lý.",
          "/blog/", "\n".join(parts)))

def build_category(key, posts):
    c = CATEGORIES[key]
    mine = [p for p in posts if p["cat"] == key]
    empty = bi("p", "Bài viết cho chủ đề này đang được chuẩn bị. Quay lại sớm nhé!",
               "Articles on this topic are on their way — check back soon.", "blog-empty")
    body = (head_block(("Chủ đề", "Topic"), (c["vi"], c["en"]), (c["intro_vi"], c["intro_en"]), c["color"]) +
            f'<section class="sec blog-body"><div class="wrap">{chips(posts, key)}' +
            (grid(mine) if mine else empty) + "</div></section>" + CTA)
    write(OUT / key / "index.html", page(f"{c['vi']} · Bài viết · ThS. Vũ Anh Quân", c["intro_vi"], f"/blog/{key}/", body))

def build_tag(key, posts):
    vi, en = TAGS[key]
    mine = [p for p in posts if key in p["tags"]]
    if not mine: return
    body = (head_block(("Dành cho", "For"), (vi, en),
                       (f"Các bài viết liên quan đến chủ đề {vi.lower()}.", f"Articles tagged {en.lower()}.")) +
            f'<section class="sec blog-body"><div class="wrap">{chips(posts, "")}{grid(mine)}</div></section>' + CTA)
    write(OUT / "tag" / key / "index.html", page(f"{vi} · Bài viết · ThS. Vũ Anh Quân", f"Bài viết dành cho {vi.lower()}.", f"/blog/tag/{key}/", body))

def build_post(p, posts):
    c = CATEGORIES[p["cat"]]
    vi_d, en_d = fmt_date(p["date"])
    src_note = {"facebook": ("Đăng lần đầu trên Facebook", "First published on Facebook"),
                "original": ("Bài viết gốc", "Original article")}.get(p.get("source"), None)
    meta_bits = [bi("span", vi_d, en_d), bi("span", f"{p['minutes']} phút đọc", f"{p['minutes']} min read")]
    if src_note: meta_bits.append(bi("span", *src_note))
    tags = "".join(f'<a href="/blog/tag/{t}/" class="tag" data-vi="{TAGS[t][0]}" data-en="{TAGS[t][1]}">{TAGS[t][0]}</a>' for t in p["tags"])
    series_box = ""
    if p.get("series") in SERIES:
        sp = sorted([q for q in posts if q.get("series") == p["series"] and not q["external"]], key=lambda q: int(q.get("series_order", 0)))
        li = "".join((f'<li class="on">{esc(q["title"])}</li>' if q is p else f'<li><a href="{q["url"]}">{esc(q["title"])}</a></li>') for q in sp)
        series_box = f'<aside class="series-box">{bi("p", "Chuỗi bài: " + SERIES[p["series"]][0], "Series: " + SERIES[p["series"]][1], "eyebrow")}<ol>{li}</ol></aside>'
    related = [q for q in posts if q is not p and q["cat"] == p["cat"]][:3]
    if len(related) < 3:
        related += [q for q in posts if q is not p and q not in related and set(q["tags"]) & set(p["tags"])][:3 - len(related)]
    rel_html = (f'<section class="sec related"><div class="wrap">{bi("h2", "Bài liên quan", "Related reading", "blog-sub")}{grid(related)}</div></section>'
                if related else "")
    draft = '<p class="draft-flag">BẢN NHÁP — chưa xuất bản</p>' if p["draft"] else ""
    ld = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"],
          "description": p["summary"], "datePublished": p["date"].isoformat(), "inLanguage": "vi",
          "mainEntityOfPage": SITE + p["url"], "articleSection": c["vi"],
          "author": {"@type": "Person", "name": "Vũ Anh Quân", "honorificPrefix": "ThS.", "url": SITE + "/about.html"},
          "publisher": {"@type": "Person", "name": "Vũ Anh Quân", "url": SITE + "/"},
          "image": SITE + p["cover"] if p.get("cover") else SITE + "/og-cover.jpg"}
    extra = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    body = f"""<article class="post" style="--cat:{c['color']}">
  <header class="post-head">
    <div class="post-col">
      {draft}<p class="crumbs"><a href="/blog/" data-vi="Bài viết" data-en="Articles">Bài viết</a><span>/</span><a href="/blog/{p['cat']}/" data-vi="{esc(c['vi'])}" data-en="{esc(c['en'])}">{c['vi']}</a></p>
      <h1 class="post-title" data-vi="{esc(p['title'])}" data-en="{esc(p['title_en'])}">{esc(p['title'])}</h1>
      {bi('p', p['summary'], p['summary_en'], 'post-dek')}
      <p class="post-meta">{'<span class="dot"></span>'.join(meta_bits)}</p>
      <p class="en-note" data-vi="" data-en="This article is currently available in Vietnamese only."></p>
    </div>
  </header>
  <div class="post-col prose" lang="vi">
{p['html']}
  </div>
  <div class="post-col post-foot">
    {('<p class="tags">' + tags + '</p>') if tags else ''}
    {series_box}
    <div class="author">
      <img src="/assets/portrait.jpg" alt="ThS. Vũ Anh Quân" width="72" height="72" loading="lazy">
      <div>
        <p class="who" data-vi="ThS. Vũ Anh Quân" data-en="Quan Anh Vu, MSW">ThS. Vũ Anh Quân</p>
        {bi('p', 'Thạc sĩ Công tác Xã hội Lâm sàng (Hoa Kỳ). Tham vấn tâm lý, đào tạo và tư vấn chiến lược về sức khỏe tinh thần.', 'Master of Social Work, clinical (USA). Counseling, training and strategic consulting in mental health.', 'bio')}
        <a href="/about.html" class="more" data-vi="Về ThS. Quân →" data-en="About Mr. Quan →">Về ThS. Quân →</a>
      </div>
    </div>
    {bi('p', 'Bài viết mang tính giáo dục, không thay thế cho chẩn đoán hay điều trị chuyên môn. Nếu bạn hoặc người thân đang gặp nguy hiểm, hãy liên hệ ngay cơ sở y tế gần nhất.', 'This article is for education and does not replace professional diagnosis or treatment. If you or someone close to you is in danger, contact your nearest medical facility right away.', 'disclaimer')}
  </div>
</article>
{rel_html}
{CTA}"""
    write(OUT / p["cat"] / p["slug"] / "index.html",
          page(f"{p['title']} · ThS. Vũ Anh Quân", p["summary"], p["url"], body, "article", extra,
               SITE + p["cover"] if p.get("cover") else None, noindex=p["draft"]))

def build_feed(posts):
    items = []
    for p in [q for q in posts if not q["external"] and not q["draft"]][:30]:
        d = datetime(p["date"].year, p["date"].month, p["date"].day).strftime("%a, %d %b %Y 00:00:00 +0700")
        items.append(f"""  <item>
    <title>{esc(p['title'])}</title>
    <link>{SITE}{p['url']}</link>
    <guid>{SITE}{p['url']}</guid>
    <pubDate>{d}</pubDate>
    <category>{esc(CATEGORIES[p['cat']]['vi'])}</category>
    <description>{esc(p['summary'])}</description>
  </item>""")
    write(OUT / "feed.xml", f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
  <title>Bài viết · ThS. Vũ Anh Quân</title>
  <link>{SITE}/blog/</link>
  <description>Bài viết về sức khỏe tinh thần của ThS. Vũ Anh Quân.</description>
  <language>vi</language>
{chr(10).join(items)}
</channel>
</rss>
""")

def build_sitemap(posts):
    live = [p for p in posts if not p["draft"]]
    urls = [(f"{SITE}/{path}", STATIC_LASTMOD, "monthly", pr) for path, pr in STATIC_PAGES]
    newest = max([p["date"] for p in live], default=date.today()).isoformat()
    urls.append((f"{SITE}/blog/", newest, "weekly", "0.8"))
    for k in CATEGORIES:
        mine = [p["date"] for p in live if p["cat"] == k]
        if mine:
            urls.append((f"{SITE}/blog/{k}/", max(mine).isoformat(), "weekly", "0.6"))
    for p in live:
        if not p["external"]:
            urls.append((SITE + p["url"], p.get("updated") or p["date"].isoformat(), "yearly", "0.7"))
    body = "\n".join(f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{m}</lastmod>\n    <changefreq>{f}</changefreq>\n    <priority>{pr}</priority>\n  </url>"
                     for u, m, f, pr in urls)
    (ROOT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}\n</urlset>\n', encoding="utf-8")

# ----------------------------------------------------------------- root-page sync
NAV_RE = re.compile(r'<nav class="nav-links" id="navLinks">.*?</nav>', re.S)
LATEST_RE = re.compile(r"<!-- BLOG:LATEST -->.*?<!-- /BLOG:LATEST -->", re.S)

def sync_root_pages(posts):
    for f in sorted(ROOT.glob("*.html")):
        s = f.read_text(encoding="utf-8")
        new = NAV_RE.sub(lambda m: nav_html("", f.name), s, count=1)
        if f.name == "index.html" and LATEST_RE.search(new):
            latest = [p for p in posts if not p["draft"]][:3]
            strip = ""
            if latest:
                cards = "\n".join(card(p, prefix="") for p in latest)
                strip = f"""<section class="sec home-blog">
  <div class="wrap">
    <div class="home-blog-head">
      <div>{bi('p', 'Bài viết', 'Articles', 'eyebrow')}{bi('h2', 'Bài viết mới', 'Latest writing', 'h2')}</div>
      <a class="more" href="blog/" data-vi="Xem tất cả bài viết →" data-en="All articles →">Xem tất cả bài viết →</a>
    </div>
    <div class="post-grid">{cards}</div>
  </div>
</section>"""
            new = LATEST_RE.sub(lambda m: f"<!-- BLOG:LATEST -->\n{strip}\n<!-- /BLOG:LATEST -->", new)
        if new != s:
            f.write_text(new, encoding="utf-8")
            print(f"  synced {f.name}")

# ----------------------------------------------------------------- main
def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")

def main():
    posts = load_posts()
    if OUT.exists():
        shutil.rmtree(OUT)
    build_hub(posts)
    for k in CATEGORIES: build_category(k, posts)
    for t in TAGS: build_tag(t, posts)
    for p in posts:
        if not p["external"]: build_post(p, posts)
    build_feed(posts)
    build_sitemap(posts)
    sync_root_pages(posts)
    n_int = sum(1 for p in posts if not p["external"])
    n_dr = sum(1 for p in posts if p["draft"])
    print(f"✓ {len(posts)} posts ({n_int} on-site, {len(posts) - n_int} external, {n_dr} drafts) → blog/")
    if DRAFTS and n_dr:
        print("⚠ built WITH drafts — rebuild without --drafts before committing")

if __name__ == "__main__":
    main()
