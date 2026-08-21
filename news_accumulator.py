import os
import json
import time
import re
from datetime import datetime

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(DATA_DIR, exist_ok=True)

STORE_FILE = os.path.join(DATA_DIR, "today_news_store.json")

def get_today_date_str():
    return datetime.now().strftime("%Y-%m-%d")

def extract_news_id(url):
    match = re.search(r'newsid-([a-zA-Z0-9]+)', url or "")
    if match:
        return match.group(1).lower()
    return (url or "").split('?')[0].lower()

def normalize_title(title):
    t = re.sub(r'[^\w\s]', '', (title or "")[:30].lower())
    return " ".join(t.split())

def load_today_store():
    """Load today's accumulated news store. Reset if date changed."""
    today = get_today_date_str()
    if os.path.exists(STORE_FILE):
        try:
            with open(STORE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data.get("date") == today:
                    return data
                else:
                    # Archive old date store
                    old_date = data.get("date", "previous")
                    archive_path = os.path.join(DATA_DIR, f"news_archive_{old_date}.json")
                    try:
                        with open(archive_path, "w", encoding="utf-8") as af:
                            json.dump(data, af, ensure_ascii=False, indent=2)
                    except Exception as e:
                        print(f"[WARN] Failed to archive old store: {e}")
        except Exception as err:
            print(f"[WARN] Error reading store file: {err}")

    # Fresh store for today
    return {
        "date": today,
        "articles": []
    }

def save_today_store(store_data):
    """Save accumulated news store to disk."""
    try:
        with open(STORE_FILE, "w", encoding="utf-8") as f:
            json.dump(store_data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[ERROR] Failed to save news store: {e}")

def accumulate_articles(new_articles):
    """
    Add new articles to today's master store.
    Deduplicates strictly by news_id and title similarity.
    Updates existing articles with fresh live timestamps.
    Returns the total accumulated articles for today.
    """
    store = load_today_store()
    existing_articles = store.get("articles", [])

    # Index existing articles by news_id and title
    article_map = {}
    for a in existing_articles:
        nid = extract_news_id(a.get("url", ""))
        ntitle = normalize_title(a.get("title", ""))
        if nid:
            article_map[nid] = a
        if ntitle:
            article_map[ntitle] = a

    added_count = 0
    updated_count = 0

    for art in new_articles:
        url = art.get("url", "")
        title = art.get("title", "")
        if not title or len(title) < 10:
            continue

        news_id = extract_news_id(url)
        norm_title = normalize_title(title)

        existing = article_map.get(news_id) or article_map.get(norm_title)

        if existing:
            # Update timestamp and metadata if fresh
            new_ts = art.get("sort_time_ms", 0)
            old_ts = existing.get("sort_time_ms", 0)
            if new_ts > old_ts or (new_ts > 0 and old_ts == 0):
                existing["sort_time_ms"] = new_ts
                existing["published"] = art.get("published", existing.get("published"))
                existing["fetch_time_ms"] = art.get("fetch_time_ms", existing.get("fetch_time_ms"))
                if art.get("image"):
                    existing["image"] = art.get("image")
                updated_count += 1
        else:
            # Add new article
            if "first_seen_time" not in art:
                art["first_seen_time"] = datetime.now().strftime("%I:%M:%S %p")
            existing_articles.append(art)
            if news_id:
                article_map[news_id] = art
            if norm_title:
                article_map[norm_title] = art
            added_count += 1

    # Sort accumulated articles newest first
    existing_articles.sort(key=lambda x: x.get("sort_time_ms", 0), reverse=True)
    store["articles"] = existing_articles
    save_today_store(store)

    if added_count > 0 or updated_count > 0:
        print(f"[ACCUMULATOR] Added: {added_count}, Updated: {updated_count}. Master Total: {len(existing_articles)}")

    return existing_articles

def get_all_accumulated_today_articles():
    """Retrieve all accumulated articles for today."""
    store = load_today_store()
    articles = store.get("articles", [])
    articles.sort(key=lambda x: x.get("sort_time_ms", 0), reverse=True)
    return articles
