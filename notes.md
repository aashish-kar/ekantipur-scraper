# Working Notes — ekantipur.com Scraper

## 1. Selectors I found

Inspected **https://ekantipur.com** in the browser (DevTools-style DOM inspection) before writing any code.

### Entertainment navigation

- Nav link: `a` with text **मनोरञ्जन** → `https://ekantipur.com/entertainment`
- Can navigate directly to that URL instead of clicking the nav item
- Page section label: `.category-name a` → text **मनोरञ्जन** (same for all articles on this page)

### Task 1 — Top 5 entertainment articles

**Page:** `https://ekantipur.com/entertainment`

**Article container:** `.category-main-wrapper .category-inner-wrapper` (take first 5)

| Field | Selector | Notes |
|-------|----------|-------|
| Title | `.category-description h2 a` | Headline link text |
| Image | `.category-image img` | See lazy-loading note below |
| Category | `.category-name a` (page-level) | Always **मनोरञ्जन** on this page — not inside each card |
| Author | `.author-name p a` | One or more author links; join with comma if multiple |

**Sample card structure:**

```html
<div class="category-inner-wrapper">
  <div class="category-description">
    <h2><a href="/entertainment/2026/...">Article headline</a></h2>
    <div class="author-name">
      <p><a href="/author/...">आर्या चन्द</a>,<a href="/author/...">ऋषिका ढकाल</a></p>
    </div>
  </div>
  <div class="category-image">
    <figure>
      <a href="..."><img class="lazy" data-src="https://assets-cdn-api.ekantipur.com/thumb.php?src=..." /></a>
    </figure>
  </div>
</div>
```

**Unusual behaviour:**

- **Lazy-loaded images:** First ~3 cards often have `src` set and `class="loaded"`. Lower cards use `class="lazy"` with the real URL in **`data-src`** and an empty or placeholder `src`. Scraper must prefer `data-src` over `src`.
- **Image URLs** are already absolute (CDN `thumb.php` URLs) — no relative paths to fix for entertainment images.
- **Authors:** All top 5 articles currently have `.author-name` elements. If missing, return `null` instead of crashing.
- **Wait:** Need `wait_for_selector(".category-inner-wrapper")` after `page.goto()` — content is rendered in the DOM but images load asynchronously.

### Task 2 — Cartoon of the day

**Location:** Homepage (`https://ekantipur.com`) — section titled **कार्टुन**

| Field | Selector | Notes |
|-------|----------|-------|
| Section | `section.e-section` containing `.cartoon-slider` | Swiper carousel widget |
| Active cartoon | `.cartoon-slider .swiper-slide-active` (or first visible slide) | |
| Title | `img[alt]` inside the slide | e.g. **गजब छ बा** |
| Image | `img` inside active slide | Lazy-loaded: real URL in **`data-src`**, empty `src` until loaded |
| Author | Caption text or `img[alt]` | Homepage slider often has **no author element**; `/cartoon` page uses `.cartoon-description p` with pattern `गजब छ बा! - अविन`. Today's cartoon may show `गजब छ बा! -` with author missing; `img alt` can be `अविनको कार्टुन` |

**Homepage slider HTML (simplified):**

```html
<section class="e-section">
  <div class="section-news">
    <h4><a href="https://ekantipur.com/cartoon">कार्टुन</a></h4>
    <div class="cartoon-slider swiper ...">
      <div class="swiper-slide c-slide swiper-slide-active">
        <figure>
          <a class="loading-img" href="https://assets-cdn-api.ekantipur.com/thumb.php?src=...">
            <img class="lazy" data-src="https://assets-cdn-api.ekantipur.com/thumb.php?src=..." alt="गजब छ बा" />
          </a>
        </figure>
      </div>
    </div>
  </div>
</section>
```

**Backup reference — `/cartoon` page first item:**

- Container: `.cartoon-wrapper` (first = most recent)
- Title: `.cartoon-description p` → e.g. `गजब छ बा! -`
- Image: `.cartoon-image img` → `src` already populated
- Author: parse from caption after `-` when present (e.g. `गजब छ बा! - अविन` → **अविन**)

**Unusual behaviour:**

- Swiper carousel — active slide may need a short wait or scroll into view before reading `data-src`
- Author is inconsistent between homepage slider and `/cartoon` archive page
- Cartoon images also go through CDN `thumb.php` wrapper URLs

## 2. What I asked the AI

**After inspecting the page (DevTools + live DOM check), I gave the assistant this instruction:**

> Write a sync Playwright function that extracts the top 5 article cards from the entertainment section of ekantipur.com.
>
> Here is one card's actual HTML:
> ```html
> <div class="category-inner-wrapper">
>   <div class="category-description">
>     <h2><a href="/entertainment/2026/...">headline text</a></h2>
>     <div class="author-name"><p><a>author name</a></p></div>
>   </div>
>   <div class="category-image">
>     <figure><img class="lazy" data-src="https://assets-cdn-api.ekantipur.com/thumb.php?src=..." /></figure>
>   </div>
> </div>
> ```
>
> Requirements:
> - navigate to https://ekantipur.com/entertainment
> - prefer data-src over src for images (lazy loading)
> - category comes from page-level `.category-name a`, not inside each card
> - author from `.author-name p a`; join multiple with comma; return null if missing
> - return a list of dicts with keys: title, image_url, category, author

**For the cartoon, I followed up with:**

> Extract cartoon of the day from ekantipur.com homepage section `.cartoon-slider .swiper-slide-active`.
> Images use data-src when lazy. If homepage has no author caption, check the first `.cartoon-wrapper` on https://ekantipur.com/cartoon.
> Caption pattern is like `गजब छ बा! - अविन`. Return dict with title, image_url, author.
> Save everything to output.json with ensure_ascii=False.

## 3. One thing it got wrong

The assistant's first draft used `img.get_attribute("src")` only for entertainment articles lower on the page. Articles #4 and #5 had `class="lazy"` with an empty `src` and the real URL only in **`data-src`**, so those image URLs came back blank/wrong.

**How I caught it:** I opened `output.json` next to https://ekantipur.com/entertainment and clicked the image URLs for articles 4 and 5 — two failed to load. I re-inspected those cards in DevTools and saw `data-src` held the real thumbnail URL.

**Fix:** Added a helper that checks `data-src`, then `data-original`, then `src`, and skips empty/data-URI values. Re-ran `uv run python scraper.py` and verified all 5 image URLs open in the browser.

**Second issue (cartoon author):** The assistant initially assumed today's cartoon author would appear in `img alt` as `अविनको कार्टुन`. On verification, the live page had caption `गजब छ बा! -` with no name after the dash, and alt was just `गजब छ बा`. Returning `null` for author was correct — not a selector bug.
