from dailyhunt_scraper import fetch_dailyhunt_politics
from news_accumulator import accumulate_articles, get_all_accumulated_today_articles

def fetch_all_sources(include_direct_channels=False):
    """
    Fetch all Marathi Politics news live strictly from Dailyhunt.
    - Source: Dailyhunt (Aggregates Navarashtra, TV9, ABP, Saam, Zee, Prabhat, etc.)
    - Accumulates all today's stories continuously into master Dailyhunt archive.
    - 100% Cloud Deployment Ready (No Selenium, pure HTTP/BS4).
    """
    all_news = []
    seen_urls = set()

    # 1. DAILYHUNT POLITICS (Aggregates all major publishers)
    print("[INFO] Fetching Dailyhunt Politics...")
    try:
        dh_news = fetch_dailyhunt_politics()
        for article in dh_news:
            url = article.get("url")
            if url and url not in seen_urls:
                seen_urls.add(url)
                all_news.append(article)
        print(f"[OK] Dailyhunt News: {len(dh_news)}")
    except Exception as e:
        print(f"[ERROR] Dailyhunt Error: {e}")

    # Accumulate all fetched articles into today's master archive
    accumulated_today = accumulate_articles(all_news)
    print(f"[OK] TOTAL COMBINED LIVE NEWS: {len(all_news)} | MASTER TODAY ARCHIVE: {len(accumulated_today)}")
    return accumulated_today