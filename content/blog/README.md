# Blog content

Each post is a Markdown file in `content/blog/<category>/<slug>.md`. The file name becomes the URL slug, for example `/blog/giac-ngu/vi-sao-nam-mai-van-khong-ngu-duoc/`.

The folder decides the category. There are 8: `adhd`, `giac-ngu`, `cang-thang`, `tram-cam`, `gia-dinh`, `quan-he`, `song-khoe`, `tham-van`.

## New post

```markdown
---
title: Tiêu đề bài viết
title_en: English title            # optional; shown with the EN toggle
date: 2026-12-02
summary: Một đến hai câu tóm tắt — dùng cho thẻ bài và mô tả SEO.
summary_en: One or two sentences.   # optional
tags: [nam-gioi, noi-lam-viec]     # nam-gioi, phu-nu, phu-huynh, noi-lam-viec, sinh-vien
source: facebook                   # facebook | original
series: start-stay-switch          # optional
series_order: 1
draft: true                        # remove when ready to publish
---

Đoạn mở bài…

## Tiêu đề mục

Nội dung, **in đậm**, *in nghiêng*, [liên kết](https://…), danh sách `-` hoặc `1.`, trích dẫn `>`.
```

For a piece published elsewhere (VOV World and so on), leave out the body and add `external: <url>` and `publisher: VOV World`. The card links out, and no page is generated.

## Build

```bash
python3 build_blog.py            # live build (drafts excluded) — commit this
python3 build_blog.py --drafts   # preview drafts locally — don't commit this output
```

The script regenerates `blog/`, `blog/feed.xml` and `sitemap.xml`. It also syncs the nav into every root page and refreshes the "Bài viết mới" strip on the home page. Never hand-edit `blog/`.

**Nav changes:** edit `NAV_ITEMS` in `build_blog.py` and rebuild, instead of editing the 6 pages by hand.

**New category or tag:** add it to `CATEGORIES` or `TAGS` in `build_blog.py`. To turn a tag (for example `nam-gioi`) into a category, add it to `CATEGORIES`, then move its posts into `content/blog/nam-gioi/`.
