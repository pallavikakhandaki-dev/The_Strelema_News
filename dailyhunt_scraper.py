import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import json
import time
import re

DAILYHUNT_POLITICS_URL = (
    "https://m.dailyhunt.in/news/india/marathi/politics"
)

def clean_text(text):
    if not text:
        return ""
    return " ".join(text.split()).strip()

def extract_news_id(url):
    """Extract unique Dailyhunt news ID (e.g. n723937272) from URL path."""
    match = re.search(r'newsid-([a-zA-Z0-9]+)', url)
    if match:
        return match.group(1).lower()
    return url.split('?')[0].lower()

known_publishers = [
    "TV9 Marathi", "ABP Majha", "Zee 24 Taas", "Saam TV", "Lokshahi Live", 
    "Civic Mirror", "Hindusthan Post", "Top News Marathi", "Navarashtra", 
    "Maharashtra Desha", "Letsupp", "NEWS डंका", "तरुण भारत जळगाव", "प्रभात", "मिरर", "लोकशाही"
]

def clean_card_title_and_publisher(raw_text):
    if not raw_text:
        return "", "Dailyhunt", "just now"

    text = " ".join(raw_text.split()).strip()
    title = text
    publisher = "Dailyhunt"
    published = "just now"

    if "•" in text:
        parts = text.rsplit("•", 1)
        published = parts[1].strip()
        before_bullet = parts[0].strip()

        matched_pub = None
        for kp in known_publishers:
            if kp.lower() in before_bullet.lower():
                matched_pub = kp
                break

        if matched_pub:
            publisher = matched_pub
            idx = before_bullet.lower().rfind(matched_pub.lower())
            if idx > 0:
                title = before_bullet[:idx].strip()
            else:
                title = before_bullet
        else:
            words = before_bullet.split()
            if len(words) >= 2:
                publisher = " ".join(words[-2:])
                title = " ".join(words[:-2])
            elif words:
                publisher = words[-1]
                title = " ".join(words[:-1])

    return title, publisher, published

def normalize_title(title):
    """Normalize title for duplicate detection."""
    t = re.sub(r'[^\w\s]', '', title[:30].lower())
    return " ".join(t.split())

def parse_relative_time_to_ms(published_str):
    if not published_str:
        return 0
    now_ms = int(time.time() * 1000)
    s = published_str.lower().strip()
    
    m = re.search(r'(\d+)\s*(?:m|min|mins|minute|minutes)', s)
    if m:
        mins = int(m.group(1))
        return now_ms - (mins * 60 * 1000)
        
    h = re.search(r'(\d+)\s*(?:h|hr|hrs|hour|hours)', s)
    if h:
        hrs = int(h.group(1))
        return now_ms - (hrs * 3600 * 1000)
        
    if 'an hour' in s or 'a hour' in s or '1 hour' in s or '1 hr' in s:
        return now_ms - (3600 * 1000)
    if 'just now' in s or 'आज' in s:
        return now_ms
    return 0

def fetch_dailyhunt_politics():
    """
    Fetch Marathi Politics news live from Dailyhunt.
    Extracts hero cards from HTML first + feed items from JSON.
    Strictly deduplicates by news_id and title similarity.
    Guarantees strict descending sort order (latest news at top).
    100% Cloud Deployment Ready (No Selenium required).
    """
    articles = []
    seen_news_ids = set()
    seen_titles = set()

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "mr-IN,mr;q=0.9,en-US;q=0.8,en;q=0.7",
        "Cache-Control": "no-cache, no-store, must-revalidate",
        "Pragma": "no-cache",
        "Expires": "0"
    }

    # Cache-busting URL to force fresh fetch on every auto-refresh
    cache_bust_url = f"{DAILYHUNT_POLITICS_URL}?_nocache={int(time.time()*1000)}"

    print("[INFO] Fetching Dailyhunt Marathi Politics (Fresh Live Feed)...")

    try:
        response = requests.get(
            cache_bust_url,
            headers=headers,
            timeout=12
        )

        if response.status_code != 200:
            print(f"[ERROR] HTTP Error {response.status_code}")
            return []

        soup = BeautifulSoup(response.text, "html.parser")

        # ----------------------------------------------------
        # 1. HTML HERO CARDS FIRST (Includes top breaking stories like FDA Action)
        # ----------------------------------------------------
        links = soup.select("a[href*='newsid-']")
        for link in links:
            href = link.get("href", "")
            if not href:
                continue

            full_url = urljoin(DAILYHUNT_POLITICS_URL, href)
            news_id = extract_news_id(full_url)
            if news_id in seen_news_ids:
                continue

            raw_title = clean_text(link.get_text(" ", strip=True))
            if len(raw_title) < 15:
                continue

            norm_title = normalize_title(raw_title)
            if norm_title in seen_titles:
                continue

            container_text = raw_title
            parent = link.parent
            for _ in range(4):
                if parent:
                    c_text = clean_text(parent.get_text(" ", strip=True))
                    if any(k in c_text.lower() for k in ["ago", "m", "h", "min", "hour", "•"]):
                        container_text = c_text
                        break
                    parent = parent.parent

            # Clean container text to separate clean title, publisher name, and time
            clean_title, publisher, published = clean_card_title_and_publisher(container_text)
            if not clean_title or len(clean_title) < 15:
                clean_title = raw_title

            # Strip publisher/time if present in clean_title
            if "•" in clean_title:
                clean_title = clean_title.rsplit("•", 1)[0].strip()
                for kp in known_publishers:
                    if kp.lower() in clean_title.lower():
                        idx = clean_title.lower().rfind(kp.lower())
                        if idx > 0:
                            clean_title = clean_title[:idx].strip()
                            publisher = kp

            # Extract Thumbnail Image (check link, parent, grandparent)
            image = None
            img_tag = link.find("img")
            if not img_tag and link.parent:
                img_tag = link.parent.find("img")
            if not img_tag and link.parent and link.parent.parent:
                img_tag = link.parent.parent.find("img")

            if img_tag:
                image = (
                    img_tag.get("src")
                    or img_tag.get("data-src")
                    or img_tag.get("data-lazy-src")
                    or img_tag.get("data-original")
                )
                if image:
                    image = str(image).strip()
                    if not image.startswith("http") or image == "0":
                        image = None
                    else:
                        image = urljoin(DAILYHUNT_POLITICS_URL, image)

            sort_ms = parse_relative_time_to_ms(published)

            seen_news_ids.add(news_id)
            seen_titles.add(norm_title)
            articles.append({
                "title": clean_title,
                "source": publisher,
                "published": published,
                "image": image,
                "url": full_url,
                "aggregator": "Dailyhunt",
                "category": "राजकारण",
                "sort_time_ms": sort_ms if sort_ms > 0 else int(time.time() * 1000),
                "fetch_time_ms": int(time.time() * 1000)
            })

        # ----------------------------------------------------
        # 2. JSON PAYLOAD & MULTI-PAGE DAILYHUNT FEED
        # ----------------------------------------------------
        next_data = soup.find("script", id="__NEXT_DATA__")
        build_id = ""
        if next_data and next_data.string:
            try:
                data = json.loads(next_data.string)
                build_id = data.get("buildId", "")
                page_props = data.get("props", {}).get("pageProps", {})
                topics = page_props.get("initialData", {}).get("topicsList", [])

                all_rows = []
                for topic in topics:
                    t_rows = topic.get("data", {}).get("data", {}).get("rows", [])
                    if t_rows:
                        all_rows.extend(t_rows)

                for row in all_rows:
                    title = clean_text(row.get("title", ""))
                    if not title or len(title) < 10:
                        continue

                    details_url = row.get("detailsPageUrl", "")
                    if not details_url:
                        continue
                    full_url = urljoin(DAILYHUNT_POLITICS_URL, details_url)

                    news_id = extract_news_id(full_url)
                    norm_title = normalize_title(title)

                    if news_id in seen_news_ids or norm_title in seen_titles:
                        continue

                    source_obj = row.get("source", {})
                    publisher = "Dailyhunt"
                    if isinstance(source_obj, dict):
                        publisher = (
                            source_obj.get("displayName")
                            or source_obj.get("sourceName")
                            or "Dailyhunt"
                        )

                    from_now = row.get("fromNow")
                    published = " ".join(from_now) if isinstance(from_now, list) else row.get("timesAgo", "आज")

                    sort_ms = parse_relative_time_to_ms(published)
                    if sort_ms == 0:
                        sort_ms = row.get("publishTime") or row.get("createdTime") or 0

                    image = row.get("contentImage")
                    if not image and row.get("thumbnailUrls"):
                        image = row["thumbnailUrls"][0]

                    if image:
                        image = str(image).strip()
                        if not image.startswith("http") or image == "0":
                            image = None

                    if image:
                        if "#DH_EMB_IMG_REP#__DHQ_" in image:
                            image = image.replace("#DH_EMB_IMG_REP#__DHQ_", "640x360_75")
                        if "w640_h360" in image:
                            image = image.replace("w640_h360", "640x360_75")
                        if "320x260_75" in image:
                            image = image.replace("320x260_75", "640x360_75")
                        if "cmd/resize/" in image:
                            image = image.replace("cmd/resize/", "cmd/crop/")

                    seen_news_ids.add(news_id)
                    seen_titles.add(norm_title)
                    articles.append({
                        "title": title,
                        "source": publisher,
                        "published": published,
                        "image": image,
                        "url": full_url,
                        "aggregator": "Dailyhunt",
                        "category": "राजकारण",
                        "sort_time_ms": sort_ms if sort_ms > 0 else int(time.time() * 1000),
                        "fetch_time_ms": int(time.time() * 1000)
                    })

            except Exception as json_err:
                print(f"[WARN] Error parsing JSON payload: {json_err}")

        # 3. FETCH ADDITIONAL DAILYHUNT PAGES VIA NEXT.JS API (Page 2 to 5)
        if build_id:
            for page in range(2, 6):
                next_page_url = f"https://m.dailyhunt.in/_next/data/{build_id}/news/india/marathi/politics.json?mode=pwa&page={page}"
                try:
                    r_page = requests.get(next_page_url, headers=headers, timeout=5)
                    if r_page.status_code == 200:
                        page_json = r_page.json()
                        p_topics = page_json.get("pageProps", {}).get("initialData", {}).get("topicsList", [])
                        p_added = 0
                        for pt in p_topics:
                            p_rows = pt.get("data", {}).get("data", {}).get("rows", [])
                            for row in p_rows:
                                title = clean_text(row.get("title", ""))
                                if not title or len(title) < 10:
                                    continue
                                details_url = row.get("detailsPageUrl", "")
                                if not details_url:
                                    continue
                                full_url = urljoin(DAILYHUNT_POLITICS_URL, details_url)
                                news_id = extract_news_id(full_url)
                                norm_title = normalize_title(title)

                                if news_id in seen_news_ids or norm_title in seen_titles:
                                    continue

                                source_obj = row.get("source", {})
                                publisher = "Dailyhunt"
                                if isinstance(source_obj, dict):
                                    publisher = (
                                        source_obj.get("displayName")
                                        or source_obj.get("sourceName")
                                        or "Dailyhunt"
                                    )

                                from_now = row.get("fromNow")
                                published = " ".join(from_now) if isinstance(from_now, list) else row.get("timesAgo", "आज")

                                sort_ms = parse_relative_time_to_ms(published)
                                if sort_ms == 0:
                                    sort_ms = row.get("publishTime") or row.get("createdTime") or 0

                                image = row.get("contentImage")
                                if not image and row.get("thumbnailUrls"):
                                    image = row["thumbnailUrls"][0]

                                if image:
                                    image = str(image).strip()
                                    if not image.startswith("http") or image == "0":
                                        image = None

                                if image:
                                    if "#DH_EMB_IMG_REP#__DHQ_" in image:
                                        image = image.replace("#DH_EMB_IMG_REP#__DHQ_", "640x360_75")
                                    if "w640_h360" in image:
                                        image = image.replace("w640_h360", "640x360_75")
                                    if "320x260_75" in image:
                                        image = image.replace("320x260_75", "640x360_75")
                                    if "cmd/resize/" in image:
                                        image = image.replace("cmd/resize/", "cmd/crop/")

                                seen_news_ids.add(news_id)
                                seen_titles.add(norm_title)
                                articles.append({
                                    "title": title,
                                    "source": publisher,
                                    "published": published,
                                    "image": image,
                                    "url": full_url,
                                    "aggregator": "Dailyhunt",
                                    "category": "राजकारण",
                                    "sort_time_ms": sort_ms if sort_ms > 0 else int(time.time() * 1000),
                                    "fetch_time_ms": int(time.time() * 1000)
                                })
                                p_added += 1
                        if p_added > 0:
                            print(f"[OK] Dailyhunt Page {page}: Loaded {p_added} additional articles")
                except Exception as p_err:
                    pass

        # Sort articles strictly descending by timestamp (newest first)
        articles.sort(key=lambda x: x.get("sort_time_ms", 0), reverse=True)

        print(f"[OK] Total Dailyhunt Marathi Political articles loaded: {len(articles)}")

    except Exception as e:
        print(f"[ERROR] Dailyhunt Fetch Error: {e}")

    return articles

def fetch_article_full_text(url, max_chars=4000, timeout=6):
    """
    Best-effort extraction of the complete article body from its Dailyhunt
    detail page — the same text a reader would see by opening the link.

    Generic <p>-tag extraction (drops script/style/nav/footer/ads first, then
    filters out short boilerplate lines) since article pages vary by
    publisher. Returns "" on any failure so callers can fall back gracefully.
    """
    if not url:
        return ""

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "mr-IN,mr;q=0.9,en-US;q=0.8,en;q=0.7",
    }

    try:
        response = requests.get(url, headers=headers, timeout=timeout)
        if response.status_code != 200:
            return ""

        soup = BeautifulSoup(response.text, "html.parser")
        for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form", "noscript"]):
            tag.decompose()

        paragraphs = [clean_text(p.get_text(" ", strip=True)) for p in soup.find_all("p")]
        paragraphs = [p for p in paragraphs if len(p) > 40]

        text = clean_text(" ".join(paragraphs))
        if not text:
            return ""

        if len(text) > max_chars:
            text = text[:max_chars].rsplit(" ", 1)[0] + "…"

        return text

    except Exception as e:
        print(f"[WARN] Article full-text fetch failed for {url}: {e}")
        return ""