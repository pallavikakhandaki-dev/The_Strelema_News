import streamlit as st
import html
import concurrent.futures
from datetime import datetime
from news_fetcher import fetch_all_sources
from news_accumulator import get_all_accumulated_today_articles
from dailyhunt_scraper import fetch_article_full_text

# ============================================================
# HOME — kiosk view: header, then the 6-tile grid <-> spotlight
# cycle. No mouse/keyboard on the TV, so nothing here needs
# interaction; everything advances on its own.
# ============================================================

HOME_DURATION_SEC = 60    # Home thumbnail-grid phase
DETAIL_DURATION_SEC = 75  # How long a single spotlighted article stays up

SOURCE_COLORS = {
    "tv9 marathi": "#f43f5e",
    "abp majha": "#38bdf8",
    "zee 24 taas": "#a855f7",
    "saam tv": "#14b8a6",
    "lokshahi live": "#eab308",
    "civic mirror": "#f59e0b",
    "hindusthan post": "#22c55e",
    "top news marathi": "#fb923c",
    "navarashtra": "#0ea5e9",
    "maharashtra desha": "#84cc16",
    "letsupp": "#e879f9",
    "dailyhunt": "#f59e0b",
}
FALLBACK_PALETTE = ["#f43f5e", "#38bdf8", "#22c55e", "#f59e0b", "#a855f7", "#14b8a6", "#eab308"]

def source_color(source):
    key = (source or "").strip().lower()
    if key in SOURCE_COLORS:
        return SOURCE_COLORS[key]
    idx = sum(ord(c) for c in key) % len(FALLBACK_PALETTE) if key else 0
    return FALLBACK_PALETTE[idx]

@st.cache_data(ttl=1800, show_spinner=False)
def get_cached_article_text(url):
    """Cache each article's full text for 30 min so repeat reloads don't refetch it."""
    return fetch_article_full_text(url)

def prefetch_article_texts(urls):
    """Fetch (or reuse cached) full article text for several URLs in parallel."""
    urls = [u for u in dict.fromkeys(u for u in urls if u)]
    if not urls:
        return {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(urls)) as executor:
        results = list(executor.map(get_cached_article_text, urls))
    return dict(zip(urls, results))

def render_tv_wall(articles):
    """Two-phase broadcast cycle, entirely client-side (no server round-trip mid-cycle):

    - Home (HOME_DURATION_SEC): the 6-tile thumbnail grid — image + channel-name tag + full title.
    - Detail (DETAIL_DURATION_SEC): a single spotlighted article — image on top, full title
      and article text below. Text that doesn't fit the screen is auto-paginated and cycles
      on its own (no scrollbar — there's no mouse/keyboard on the TV to use one).

    The two phases alternate one full article at a time: Home -> article #6 -> Home ->
    article #5 -> Home -> article #4 -> ... wrapping back to #6 once every article has
    had its turn, always returning to Home in between.
    """
    if not articles:
        st.info("सध्या दाखवण्यासाठी बातम्या उपलब्ध नाहीत.", icon=":material/info:")
        return

    article_texts = prefetch_article_texts([a.get("url", "") for a in articles])

    home_tiles = []
    detail_panels = []
    for i, article in enumerate(articles):
        title = html.escape(article.get("title", "शीर्षक उपलब्ध नाही"))
        source = html.escape(article.get("source", "न्यूज"))
        image = article.get("image")
        url = article.get("url", "")
        accent = source_color(article.get("source", ""))
        has_image = bool(image and isinstance(image, str) and image.startswith("http"))
        img_style = f"background-image:url('{image}');" if has_image else ""

        # ---- Home thumbnail: image + channel-name tag, full title below (no truncation) ----
        empty_icon = '<span class="tv-tile-empty">📰</span>' if not has_image else ""
        tile_body = (
            f'<div class="tv-tile-img" style="{img_style}">'
            f'{empty_icon}'
            f'<span class="tv-tile-tag" style="background:{accent};">{source}</span>'
            f'</div>'
            f'<div class="tv-tile-title">{title}</div>'
        )
        if url:
            home_tiles.append(f'<a class="tv-tile" href="{url}" target="_blank" rel="noopener noreferrer">{tile_body}</a>')
        else:
            home_tiles.append(f'<div class="tv-tile">{tile_body}</div>')

        # ---- Detail spotlight panel: fixed thumbnail card + heading side by
        # side (hero row), then the full article text below, same as the
        # source website ----
        if has_image:
            detail_img = f'<div class="tv-detail-img" style="{img_style}"></div>'
        else:
            detail_img = '<div class="tv-detail-img" style="display:flex;align-items:center;justify-content:center;font-size:64px;color:#94a3b8;">📰</div>'

        body_text = html.escape(article_texts.get(url, "") or "")
        if not body_text:
            body_text = "पूर्ण मजकूर उपलब्ध नाही — वरील शीर्षकावर आधारित बातमी."

        detail_panels.append(
            f'<div class="tv-detail-panel{" active" if i == 0 else ""}" data-idx="{i}">'
            f'<div class="tv-detail-hero">'
            f'<div class="tv-detail-media">{detail_img}</div>'
            f'<div class="tv-detail-heading">'
            f'<span class="tv-detail-cat" style="background:{accent};">{source}</span>'
            f'<div class="tv-detail-title">{title}</div>'
            f'<div class="tv-detail-progress-track"><div class="tv-detail-progress-fill"></div></div>'
            f'</div>'
            f'</div>'
            f'<div class="tv-detail-body-wrap"><div class="tv-detail-body" data-text="{body_text}"></div></div>'
            f'</div>'
        )

    home_html = "".join(home_tiles)
    detail_html = "".join(detail_panels)

    st.html(
        f"""
        <div class="tv-wall">
            <div class="tv-grid-wrap" id="tv-home"><div class="tv-grid">{home_html}</div></div>
            <div class="tv-detail" id="tv-detail">{detail_html}</div>
        </div>
        <script>
            (function() {{
                var HOME_MS = {HOME_DURATION_SEC * 1000};
                var DETAIL_MS = {DETAIL_DURATION_SEC * 1000};
                var homeEl = document.getElementById('tv-home');
                var detailEl = document.getElementById('tv-detail');
                var panels = detailEl.querySelectorAll('.tv-detail-panel');
                var count = panels.length;
                var STORAGE_KEY = 'tv_wall_state_v1';

                // A generation guard: every time this block runs (each auto-refresh
                // re-injects it fresh), older timer chains from a previous run detect
                // they're stale here and stop themselves instead of piling up.
                window.__tvWallGen = (window.__tvWallGen || 0) + 1;
                var myGen = window.__tvWallGen;
                var pageCycleTimer = null;

                function duration(phase) {{ return phase === 'home' ? HOME_MS : DETAIL_MS; }}

                function loadState() {{
                    try {{
                        var parsed = JSON.parse(sessionStorage.getItem(STORAGE_KEY));
                        if (parsed && typeof parsed.idx === 'number' && parsed.idx < count && parsed.phaseStart) {{
                            return parsed;
                        }}
                    }} catch (e) {{}}
                    return {{ phase: 'home', idx: count - 1, phaseStart: Date.now() }};
                }}

                function saveState(state) {{
                    try {{ sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state)); }} catch (e) {{}}
                }}

                // Move to the next phase: home -> this article's detail, or
                // detail -> home (counting the index down: 6th, 5th, 4th, ...).
                function advance(state) {{
                    if (state.phase === 'home') {{
                        state.phase = 'detail';
                    }} else {{
                        state.idx = (state.idx - 1 + count) % count;
                        state.phase = 'home';
                    }}
                    state.phaseStart = Date.now();
                    return state;
                }}

                // Splits a panel's full article text into screen-fitting pages by
                // measuring real rendered height — there's no scrollbar a TV viewer
                // can use, so overflowing text is auto-paged instead.
                function paginate(bodyEl) {{
                    if (bodyEl.__pages) return bodyEl.__pages;
                    var fullText = bodyEl.getAttribute('data-text') || '';
                    var words = fullText.split(' ');
                    var pages = [];
                    var pageWords = [];
                    bodyEl.textContent = '';
                    for (var i = 0; i < words.length; i++) {{
                        pageWords.push(words[i]);
                        bodyEl.textContent = pageWords.join(' ');
                        if (bodyEl.scrollHeight > bodyEl.clientHeight + 2 && pageWords.length > 1) {{
                            pageWords.pop();
                            pages.push(pageWords.join(' '));
                            pageWords = [words[i]];
                        }}
                    }}
                    if (pageWords.length) pages.push(pageWords.join(' '));
                    if (!pages.length) pages = [fullText];
                    bodyEl.__pages = pages;
                    return pages;
                }}

                // Cycles a long article's pages within its own remaining time budget.
                // Articles that fit in one page just show it, unchanged, for the duration.
                function startPageCycle(panel, remainingMs) {{
                    if (pageCycleTimer) {{ clearTimeout(pageCycleTimer); pageCycleTimer = null; }}
                    var bodyEl = panel.querySelector('.tv-detail-body');
                    if (!bodyEl) return;
                    var pages = paginate(bodyEl);
                    bodyEl.textContent = pages[0];
                    if (pages.length <= 1) return;

                    var perPage = Math.max(3000, remainingMs / pages.length);
                    var pageIdx = 0;
                    function showNextPage() {{
                        if (myGen !== window.__tvWallGen) return;
                        pageIdx = (pageIdx + 1) % pages.length;
                        bodyEl.textContent = pages[pageIdx];
                        pageCycleTimer = setTimeout(showNextPage, perPage);
                    }}
                    pageCycleTimer = setTimeout(showNextPage, perPage);
                }}

                function render(state, remainingMs) {{
                    if (pageCycleTimer) {{ clearTimeout(pageCycleTimer); pageCycleTimer = null; }}
                    if (state.phase === 'home') {{
                        detailEl.style.display = 'none';
                        homeEl.style.display = 'block';
                    }} else {{
                        homeEl.style.display = 'none';
                        detailEl.style.display = 'block';
                        panels.forEach(function(p, j) {{ p.classList.toggle('active', j === state.idx); }});
                        startPageCycle(panels[state.idx], remainingMs);
                    }}
                }}

                // Depletes the active panel's bar smoothly toward 0 over the
                // real time left, so a mid-phase reload resumes correctly
                // instead of restarting the countdown from full.
                function updateProgressBar(state, remainingMs) {{
                    if (state.phase !== 'detail') return;
                    var activePanel = detailEl.querySelector('.tv-detail-panel.active');
                    var fill = activePanel ? activePanel.querySelector('.tv-detail-progress-fill') : null;
                    if (!fill) return;
                    var pct = Math.max(0, Math.min(100, (remainingMs / DETAIL_MS) * 100));
                    fill.style.transition = 'none';
                    fill.style.width = pct + '%';
                    void fill.offsetWidth;  // force reflow so the transition below actually animates
                    fill.style.transition = 'width ' + Math.max(0, remainingMs) + 'ms linear';
                    fill.style.width = '0%';
                }}

                function loop() {{
                    if (myGen !== window.__tvWallGen) return;  // a newer run has taken over

                    // Catch up on any phase(s) that fully elapsed while this tab was
                    // reloaded/away, using real elapsed time — never resets to zero.
                    var state = loadState();
                    var elapsed = Date.now() - state.phaseStart;
                    while (elapsed >= duration(state.phase)) {{
                        state = advance(state);
                        elapsed = Date.now() - state.phaseStart;
                    }}
                    saveState(state);

                    var remaining = Math.max(500, duration(state.phase) - elapsed);
                    render(state, remaining);
                    updateProgressBar(state, remaining);

                    setTimeout(function() {{
                        if (myGen !== window.__tvWallGen) return;
                        saveState(advance(loadState()));
                        loop();
                    }}, remaining);
                }}

                loop();
            }})();
        </script>
        """,
        unsafe_allow_javascript=True
    )

# ============================================================
# HEADER
# ============================================================
now = datetime.now()
st.html(
    f"""
    <div class="bh-wrap">
        <span class="bh-live"><span class="bh-live-dot"></span>LIVE</span>
        <div class="bh-center">
            <div class="bh-title">THE STRELEMA NEWS</div>
            <div class="bh-divider">
                <span class="bh-divider-line"></span>
                <span class="bh-divider-dot"></span>
                <span class="bh-divider-line right"></span>
            </div>
            <div class="bh-subtitle">रिअल-टाइम राजकीय बातम्या, प्रत्येक क्षण महत्त्वाचा</div>
        </div>
        <div class="bh-right">
            <span>📅 {now.strftime('%d %B %Y')}</span>
            <span class="bh-sep"></span>
            <span class="bh-clock">🕒 <span id="tv-header-clock">{now.strftime('%I:%M %p')}</span></span>
        </div>
    </div>
    <script>
        (function() {{
            var el = document.getElementById('tv-header-clock');
            if (!el) return;
            setInterval(function() {{
                el.textContent = new Date().toLocaleTimeString('en-US', {{ hour: '2-digit', minute: '2-digit', hour12: true }});
            }}, 1000);
        }})();
    </script>
    """,
    unsafe_allow_javascript=True
)

# ============================================================
# LIVE NEWS — a fragment so periodic refreshes (fetch + re-render)
# happen silently over the websocket, not via a browser page reload.
# That's what caused a visible blank/black flash before; this way
# new news simply appears in place, and the wall's own JS cycle
# (sessionStorage-backed) is never interrupted.
# ============================================================
refresh_interval_str = st.session_state.refresh_interval_select
enable_auto_refresh = st.session_state.enable_auto_refresh_toggle

refresh_sec = 0
if enable_auto_refresh and "बंद" not in refresh_interval_str:
    if "1.5" in refresh_interval_str or "90" in refresh_interval_str:
        refresh_sec = 90
    elif "2" in refresh_interval_str or "120" in refresh_interval_str:
        refresh_sec = 120
    elif "1" in refresh_interval_str or "60" in refresh_interval_str:
        refresh_sec = 60
    elif "30" in refresh_interval_str:
        refresh_sec = 30

@st.fragment(run_every=refresh_sec if refresh_sec else None)
def live_news_section():
    try:
        fetch_all_sources(include_direct_channels=False)
    except Exception as fetch_err:
        st.warning(f"बातमी अपडेट त्रुटी: {fetch_err}")

    articles = get_all_accumulated_today_articles()

    # Remove duplicate URLs
    unique_articles = {}
    for article in articles:
        url = article.get("url", "")
        if url and url not in unique_articles:
            unique_articles[url] = article

    filtered_articles = list(unique_articles.values())

    st.toast(f"🔄 बॅकएंड अपडेट पूर्ण! वेळ: {datetime.now().strftime('%I:%M:%S %p')}", icon="✅")

    tv_articles = filtered_articles[:6]
    render_tv_wall(tv_articles)

live_news_section()
