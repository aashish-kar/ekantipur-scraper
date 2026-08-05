"""
Playwright scraper for ekantipur.com — Dataweav take-home test.

Extracts top 5 entertainment articles and the cartoon of the day.
Run with: uv run python scraper.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import Page, sync_playwright

BASE_URL = "https://ekantipur.com"
ENTERTAINMENT_URL = f"{BASE_URL}/entertainment"
OUTPUT_PATH = Path(__file__).parent / "output.json"


def absolute_url(page_url: str, raw_url: str | None) -> str | None:
    """Return a full URL, joining relative paths against the current page."""
    if not raw_url or not raw_url.strip():
        return None
    return urljoin(page_url, raw_url.strip())


def image_url_from_element(page_url: str, img) -> str | None:
    """
    Prefer data-src over src because ekantipur lazy-loads many thumbnails.
    The placeholder in src is often empty or generic.
    """
    if img is None:
        return None
    for attr in ("data-src", "data-original", "data-lazy-src", "src"):
        url = absolute_url(page_url, img.get_attribute(attr))
        if url and not url.startswith("data:"):
            return url
    return None


def extract_entertainment_news(page: Page) -> list[dict]:
    """Navigate to the entertainment section and scrape the top 5 articles."""
    page.goto(ENTERTAINMENT_URL, wait_until="domcontentloaded")
    page.wait_for_selector(".category-inner-wrapper")

    # Category label lives at page level, not inside each card.
    category_el = page.query_selector(".category-name a")
    category = category_el.inner_text().strip() if category_el else None

    cards = page.query_selector_all(".category-main-wrapper .category-inner-wrapper")
    articles: list[dict] = []

    for card in cards[:5]:
        title_el = card.query_selector(".category-description h2 a")
        title = title_el.inner_text().strip() if title_el else None

        img_el = card.query_selector(".category-image img")
        image_url = image_url_from_element(page.url, img_el)

        author_links = card.query_selector_all(".author-name p a, .author-name a")
        author_names = [
            link.inner_text().strip()
            for link in author_links
            if link.inner_text().strip()
        ]
        author = ", ".join(author_names) if author_names else None

        articles.append(
            {
                "title": title,
                "image_url": image_url,
                "category": category,
                "author": author,
            }
        )

    return articles


def split_cartoon_caption(caption: str) -> tuple[str, str | None]:
    """Split 'title - author' captions, handling ASCII and Unicode dashes."""
    parts = re.split(r"\s*[-–—]\s*", caption.strip(), maxsplit=1)
    title = parts[0].strip()
    author = parts[1].strip() if len(parts) > 1 and parts[1].strip() else None
    return title, author


def parse_cartoon_author(caption: str | None, alt_text: str | None) -> str | None:
    """
    Cartoon captions use patterns like 'गजब छ बा! - अविन'.
    When the caption has no author, fall back to alt text like 'अविनको कार्टुन'.
    """
    if caption:
        _, author = split_cartoon_caption(caption)
        if author:
            return author

    if alt_text:
        match = re.match(r"^(.+?)को\s+कार्टुन$", alt_text.strip())
        if match:
            return match.group(1).strip()

    return None


def parse_cartoon_title(caption: str | None, alt_text: str | None) -> str | None:
    """Use caption text before the dash, otherwise the image alt attribute."""
    if caption:
        title, _ = split_cartoon_caption(caption)
        if title:
            return title
    if alt_text:
        return alt_text.strip()
    return None


def extract_cartoon_of_the_day(page: Page) -> dict:
    """
    Scrape the homepage cartoon carousel.

    The active swiper slide is the current cartoon. If author is missing on the
    homepage, cross-check the first item on /cartoon as a fallback.
    """
    page.goto(BASE_URL, wait_until="domcontentloaded")
    page.wait_for_selector(".cartoon-slider")

    slide = page.query_selector(".cartoon-slider .swiper-slide-active")
    if slide is None:
        slide = page.query_selector(".cartoon-slider .swiper-slide")

    if slide is None:
        return {"title": None, "image_url": None, "author": None}

    img_el = slide.query_selector("img")
    alt_text = img_el.get_attribute("alt").strip() if img_el and img_el.get_attribute("alt") else None
    image_url = image_url_from_element(page.url, img_el)
    caption = None

    # Homepage slider usually has no caption; try /cartoon for richer metadata.
    page.goto(f"{BASE_URL}/cartoon", wait_until="domcontentloaded")
    page.wait_for_selector(".cartoon-wrapper")

    wrapper = page.query_selector(".cartoon-wrapper")
    caption_el = wrapper.query_selector(".cartoon-description p") if wrapper else None
    caption = caption_el.inner_text().strip() if caption_el else None

    if wrapper:
        img_el = wrapper.query_selector(".cartoon-image img")
        alt_text = img_el.get_attribute("alt").strip() if img_el and img_el.get_attribute("alt") else alt_text
        image_url = image_url_from_element(page.url, img_el) or image_url

    return {
        "title": parse_cartoon_title(caption, alt_text),
        "image_url": image_url,
        "author": parse_cartoon_author(caption, alt_text),
    }


def scrape() -> dict:
    """Run both extraction tasks and return the combined payload."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()

        try:
            entertainment_news = extract_entertainment_news(page)
            cartoon_of_the_day = extract_cartoon_of_the_day(page)
        finally:
            browser.close()

    return {
        "entertainment_news": entertainment_news,
        "cartoon_of_the_day": cartoon_of_the_day,
    }


def main() -> None:
    data = scrape()
    with OUTPUT_PATH.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
    print(f"Saved {len(data['entertainment_news'])} articles to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
