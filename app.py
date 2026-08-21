import streamlit as st
import time
import re
from datetime import datetime
from news_fetcher import fetch_all_sources
from excel_exporter import generate_excel_bytes, generate_csv_bytes, prepare_articles_dataframe

# ============================================================
# PAGE CONFIG
# ============================================================
st.set_page_config(
    page_title="The Strelema News - Marathi Politics",
    page_icon="📰",
    layout="wide"
)

# ============================================================
# CUSTOM CSS — TV WALL / BROADCAST STYLE
# (Colors and fonts come from .streamlit/config.toml theme;
#  this only adds effects native widgets cannot do — glow
#  pulses and the news-card image treatment.)
# ============================================================
st.markdown(
    """
    <style>
    .header-container {
        background: linear-gradient(135deg, #1e293b 0%, #0b1220 100%);
        padding: 10px 18px;
        border-radius: 10px;
        margin-bottom: 10px;
        border: 1px solid #243049;
    }
    .tv-clock {
        font-size: 15px;
        font-weight: 600;
        color: #f8fafc;
        font-variant-numeric: tabular-nums;
        text-align: right;
    }
    .tv-date {
        font-size: 11px;
        color: #94a3b8;
        text-align: right;
    }
    .live-badge {
        display: inline-flex;
        align-items: center;
        background: rgba(244, 63, 94, 0.15);
        color: #fb7185;
        padding: 4px 10px;
        border-radius: 20px;
        font-weight: 500;
        font-size: 12px;
        border: 1px solid rgba(244, 63, 94, 0.35);
    }
    .live-dot, .live-dot-sm {
        background-color: #f43f5e;
        border-radius: 50%;
        display: inline-block;
        box-shadow: 0 0 8px #f43f5e;
        animation: pulse 1.5s infinite;
    }
    .live-dot { height: 7px; width: 7px; margin-right: 6px; }
    .live-dot-sm { height: 7px; width: 7px; margin-right: 6px; }
    [data-testid="stMetricValue"] { font-size: 22px; }
    [data-testid="stMetric"] { padding: 10px 14px; }
    @keyframes pulse {
        0% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(244, 63, 94, 0.7); }
        70% { transform: scale(1); box-shadow: 0 0 0 8px rgba(244, 63, 94, 0); }
        100% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(244, 63, 94, 0); }
    }

    /* ---- TV grid cards ---- */
    .tv-card-img {
        height: 168px;
        border-radius: 10px;
        background-size: cover;
        background-position: center;
        margin-bottom: 10px;
        position: relative;
    }
    .tv-card-img-empty {
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 44px;
        background: #141c2f;
        border: 1px solid #243049;
    }
    .tv-source-tag {
        display: inline-block;
        font-size: 12px;
        font-weight: 600;
        padding: 3px 10px;
        border-radius: 6px;
        border: 1px solid;
        margin-bottom: 8px;
    }
    .tv-card-title {
        font-size: 16px;
        font-weight: 500;
        line-height: 1.4;
        color: #f1f5f9;
        margin-bottom: 6px;
        min-height: 44px;
    }
    .tv-breaking-tag {
        display: inline-flex;
        align-items: center;
        background: #f43f5e;
        color: #fff;
        font-size: 11px;
        font-weight: 700;
        padding: 2px 8px;
        border-radius: 5px;
        margin-bottom: 8px;
        letter-spacing: 0.3px;
    }

    /* ---- Excel / card list view ---- */
    .source-tag {
        display: inline-block;
        font-size: 13px;
        font-weight: 500;
        color: #38bdf8;
        background: rgba(56, 189, 248, 0.12);
        padding: 3px 10px;
        border-radius: 6px;
        margin-bottom: 8px;
    }
    .news-title {
        font-size: 17px;
        font-weight: 500;
        line-height: 1.45;
        color: #f1f5f9;
        margin-bottom: 8px;
    }
    .news-time {
        font-size: 13px;
        color: #94a3b8;
        margin-bottom: 4px;
    }
    </style>
    """,
    unsafe_allow_html=True
)

# ============================================================
# STREAMLIT COMPATIBILITY HELPERS
# ============================================================
def format_dynamic_time(article):
    """Dynamically compute relative time string (e.g. 5 mins ago, 12 mins ago) on every page render."""
    ts = article.get("sort_time_ms") or article.get("fetch_time_ms")
    if ts and isinstance(ts, (int, float)) and ts > 0:
        now_ms = int(time.time() * 1000)
        diff_sec = max(0, int((now_ms - ts) / 1000))
        diff_min = int(diff_sec / 60)

        if diff_min < 1:
            return "अवघ्या काही सेकंदांपूर्वी (Just now)"
        elif diff_min < 60:
            return f"{diff_min} मिनिटांपूर्वी ({diff_min} mins ago)"
        else:
            diff_hr = int(diff_min / 60)
            return f"{diff_hr} तासांपूर्वी ({diff_hr} hr ago)"

    return article.get("published", "आज")

def is_within_1_hour(article):
    """Check if article was published within the last 1 hour for UI Cards view."""
    ts = article.get("sort_time_ms") or article.get("fetch_time_ms")
    if ts and isinstance(ts, (int, float)) and ts > 0:
        now_ms = int(time.time() * 1000)
        diff_sec = max(0, int((now_ms - ts) / 1000))
        if diff_sec <= 3600:
            return True
        return False

    pub = str(article.get("published", "")).lower()
    if not pub or pub == "आज" or "just now" in pub:
        return True

    if any(k in pub for k in ["sec", "min", "मज", "मिनिट", "minute"]):
        return True

    if any(k in pub for k in ["an hour", "1 hour", "1hr", "1 hr", "1h ago"]):
        return True

    match = re.search(r'(\d+)\s*(?:hour|hours|hr|hrs|तास)', pub)
    if match:
        hours = int(match.group(1))
        if hours > 1:
            return False
        return True

    return True

def is_breaking(article, within_sec=300):
    """True if article arrived within the last few minutes — used for the BREAKING tag."""
    ts = article.get("sort_time_ms") or article.get("fetch_time_ms")
    if ts and isinstance(ts, (int, float)) and ts > 0:
        diff_sec = max(0, int(time.time() * 1000 - ts) / 1000)
        return diff_sec <= within_sec
    return False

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

# ============================================================
# HEADER
# ============================================================
now = datetime.now()
st.html(
    f"""
    <div class="header-container">
        <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;">
            <span class="live-badge"><span class="live-dot"></span> LIVE MONITORING</span>
            <div style="display:flex; align-items:center; gap:10px;">
                <div class="tv-clock" id="tv-header-clock">{now.strftime('%I:%M:%S %p')}</div>
                <div class="tv-date">• {now.strftime('%d %b %Y')}</div>
            </div>
        </div>
    </div>
    <script>
        (function() {{
            var el = document.getElementById('tv-header-clock');
            if (!el) return;
            setInterval(function() {{
                el.textContent = new Date().toLocaleTimeString('en-US', {{ hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true }});
            }}, 1000);
        }})();
    </script>
    """,
    unsafe_allow_javascript=True
)

# ============================================================
# FETCH NEWS & ACCUMULATE TODAY'S MASTER STORE
# ============================================================
from news_accumulator import get_all_accumulated_today_articles

try:
    fetch_all_sources(include_direct_channels=False)
except Exception as fetch_err:
    st.warning(f"बातमी अपडेट त्रुटी: {fetch_err}")

# Load all accumulated stories collected today
articles = get_all_accumulated_today_articles()

# Remove duplicate URLs
unique_articles = {}
for article in articles:
    url = article.get("url", "")
    if url and url not in unique_articles:
        unique_articles[url] = article

articles = list(unique_articles.values())
filtered_articles = articles
ui_1hour_articles = [a for a in filtered_articles if is_within_1_hour(a)]

# ============================================================
# SIDEBAR — CONTROL PANEL
# ============================================================
st.session_state.setdefault("admin_authenticated", False)
st.session_state.setdefault("tv_mode", True)

ADMIN_PASSWORD = st.secrets.get("admin", {}).get("password", "")

@st.dialog("🔐 अ‍ॅडमिन लॉगिन (Admin login)")
def admin_login_dialog():
    if not ADMIN_PASSWORD:
        st.warning(
            "अ‍ॅडमिन पासवर्ड सेट केलेला नाही. `.streamlit/secrets.toml` मध्ये "
            '`[admin]` आणि `password = "..."` जोडा.',
            icon=":material/warning:"
        )
        return
    st.caption("नियंत्रण कक्ष उघडण्यासाठी पासवर्ड टाका.")
    pwd = st.text_input("पासवर्ड (Password)", type="password", key="admin_pwd_input")
    with st.container(horizontal=True):
        if st.button("लॉगिन करा (Login)", type="primary", icon=":material/login:", width="stretch"):
            if pwd == ADMIN_PASSWORD:
                st.session_state.admin_authenticated = True
                st.rerun()
            else:
                st.error("चुकीचा पासवर्ड (Incorrect password)", icon=":material/error:")
        if st.button("रद्द करा (Cancel)", width="stretch"):
            st.rerun()

# Top-right admin control — no sidebar; the TV wall stays full-width and
# distraction-free for everyone, settings live behind one button/popover.
with st.container(horizontal=True, horizontal_alignment="right"):
    if not st.session_state.admin_authenticated:
        if st.button("Admin", key="admin_open_btn", icon=":material/lock:"):
            admin_login_dialog()

        tv_mode = st.session_state.tv_mode
        enable_auto_refresh = True
        refresh_interval_str = "1.5 मिनिटे (90 sec)"
    else:
        with st.popover("⚙️ नियंत्रण कक्ष (Control panel)", icon=":material/settings:"):
            tv_mode = st.toggle(
                "📺 वेब टीव्ही मोड (TV wall mode)",
                value=st.session_state.get("tv_mode", True),
                key="tv_mode",
                help="मोठ्या टीव्ही/मॉनिटरवर सतत मॉनिटरिंगसाठी - ६ बातम्यांचा भव्य ग्रिड + स्क्रोलिंग टिकर."
            )

            if st.button("🔄 आताच अपडेट करा (Refresh)", icon=":material/refresh:", width="stretch"):
                st.rerun()

            st.divider()

            enable_auto_refresh = st.toggle("ऑटो-रिफ्रेश चालू ठेवा (Auto refresh)", value=True)
            refresh_interval_str = st.selectbox(
                "रिफ्रेशचा कालावधी (Interval):",
                ["1.5 मिनिटे (90 sec)", "2 मिनिटे (120 sec)", "1 मिनिट (60 sec)", "30 सेकंद (30 sec)", "रिफ्रेश बंद (Off)"],
                index=0
            )

            st.divider()

            if st.button("🔓 लॉगआउट (Logout)", icon=":material/logout:", width="stretch"):
                st.session_state.admin_authenticated = False
                st.rerun()

    refresh_ms = 0
    refresh_sec = 0
    if enable_auto_refresh and "बंद" not in refresh_interval_str:
        if "1.5" in refresh_interval_str or "90" in refresh_interval_str:
            refresh_ms, refresh_sec = 90000, 90
        elif "2" in refresh_interval_str or "120" in refresh_interval_str:
            refresh_ms, refresh_sec = 120000, 120
        elif "1" in refresh_interval_str or "60" in refresh_interval_str:
            refresh_ms, refresh_sec = 60000, 60
        elif "30" in refresh_interval_str:
            refresh_ms, refresh_sec = 30000, 30

with st.container(horizontal=True, horizontal_alignment="right"):
    if refresh_ms > 0:
        st.caption(f"🟢 स्वयंचलित अपडेट चालू (दर {refresh_sec} सेकंदांनी)")
    else:
        st.caption("🔴 ऑटो-रिफ्रेश बंद आहे")

if refresh_ms > 0:
    st.html(
        f"""
        <script>
            setTimeout(function() {{ window.location.reload(); }}, {refresh_ms});
        </script>
        """,
        unsafe_allow_javascript=True
    )

# ============================================================
# METRICS ROW
# ============================================================
with st.container(horizontal=True):
    st.metric("आजच्या बातम्या (Today)", f"{len(filtered_articles)}", border=True)
    st.metric("मागील १ तासात (Last 1 hr)", f"{len(ui_1hour_articles)}", border=True)
    st.metric("स्त्रोत (Sources)", f"{len({a.get('source', '') for a in filtered_articles})}", border=True)
    st.metric("अंतिम अपडेट (Last update)", now.strftime("%I:%M:%S %p"), border=True)

st.toast(f"🔄 बॅकएंड अपडेट पूर्ण! वेळ: {now.strftime('%I:%M:%S %p')}", icon="✅")

# ============================================================
# SHARED RENDER HELPERS
# ============================================================
def get_tv_rotation(items, size=6, pool_size=24, cycle_seconds=30):
    """Time-based rotating window so each auto-refresh cycles the wall to the next set of headlines."""
    pool = [a for a in items if a.get("title")][:pool_size]
    n = len(pool)
    if n <= size:
        return pool
    bucket = int(time.time() // max(cycle_seconds, 15))
    start = (bucket * size) % n
    doubled = pool + pool
    return doubled[start:start + size]

def render_tv_card(article, rank):
    title = article.get("title", "शीर्षक उपलब्ध नाही")
    source = article.get("source", "न्यूज")
    image = article.get("image")
    published = format_dynamic_time(article)
    url = article.get("url", "")
    accent = source_color(source)

    with st.container(border=True, height="stretch", key=f"tv_card_{rank}"):
        if image and isinstance(image, str) and image.startswith("http"):
            st.html(f'<div class="tv-card-img" style="background-image:url(\'{image}\');"></div>')
        else:
            st.html('<div class="tv-card-img tv-card-img-empty">📰</div>')

        if is_breaking(article):
            st.html('<span class="tv-breaking-tag">🔴 ब्रेकिंग</span><br/>')

        st.html(
            f'<span class="tv-source-tag" style="background:{accent}22; color:{accent}; border-color:{accent}55;">📌 {source}</span>'
        )
        st.html(f'<div class="tv-card-title">{title}</div>')
        st.caption(f"🕒 {published}")
        if url:
            st.link_button("मूळ बातमी वाचा →", url, width="stretch")

def render_cards_list(items, empty_msg):
    if not items:
        st.info(empty_msg, icon=":material/info:")
        return
    for article in items:
        title = article.get("title", "शीर्षक उपलब्ध नाही")
        source = article.get("source", "न्यूज")
        image = article.get("image")
        published = format_dynamic_time(article)
        url = article.get("url", "")

        with st.container(border=True):
            image_col, content_col = st.columns([2.8, 5.2])
            with image_col:
                if image and isinstance(image, str) and image.startswith("http"):
                    st.html(
                        f"""
                        <div style="position: relative; width: 100%; height: 200px; overflow: hidden; border-radius: 10px;">
                            <img src="{image}" style="width: 100%; height: 200px; object-fit: cover; border-radius: 10px;"
                                 onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';" />
                            <div style="display: none; height: 200px; background: #141c2f; border-radius: 10px; align-items: center; justify-content: center; font-size: 50px;">📰</div>
                        </div>
                        """,
                        unsafe_allow_javascript=True
                    )
                else:
                    st.html('<div style="height:200px; background:#141c2f; border-radius:10px; display:flex; align-items:center; justify-content:center; font-size:50px;">📰</div>')

            with content_col:
                st.html(f'<span class="source-tag">📌 {source}</span>')
                st.html(f'<div class="news-title">{title}</div>')
                if published:
                    st.html(f'<div class="news-time">🕒 {published}</div>')
                if url:
                    st.link_button("मूळ बातमी वाचा →", url)

def render_excel_view(items):
    st.subheader("📊 आजच्या सर्व बातम्यांचा डेटा तक्ता (Excel table view)")
    st.caption("येथे आजच्या सर्व बातम्यांची शीर्षके आणि लिंक्स तक्त्याच्या स्वरूपात पाहू शकता तसेच एक्सेल फाईल डाऊनलोड करू शकता.")

    if not items:
        st.info("तक्त्यामध्ये दर्शवण्यासाठी कोणतीही बातमी उपलब्ध नाही.", icon=":material/info:")
        return

    df_display = prepare_articles_dataframe(items)

    with st.container(horizontal=True):
        st.download_button(
            label="📊 एक्सेल फाईल डाऊनलोड करा (.xlsx)",
            data=generate_excel_bytes(items),
            file_name=f"Marathi_Politics_News_{datetime.now().strftime('%Y-%m-%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            icon=":material/download:",
            width="stretch"
        )
        st.download_button(
            label="📄 CSV फाईल डाऊनलोड करा (.csv)",
            data=generate_csv_bytes(items),
            file_name=f"Marathi_Politics_News_{datetime.now().strftime('%Y-%m-%d')}.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch"
        )

    st.dataframe(
        df_display,
        column_config={
            "बातमीची लिंक (News Link)": st.column_config.LinkColumn("बातमीची लिंक", display_text="बातमी उघडा →"),
            "थंबनेल इमेज लिंक (Image Link)": st.column_config.LinkColumn("प्रतिमा लिंक", display_text="इमेज पहा 🖼️")
        },
        hide_index=True,
        height=600,
        width="stretch"
    )

# ============================================================
# MAIN CONTENT
# ============================================================
if tv_mode:
    # ---- TV WALL: 6-tile broadcast grid ----
    TV_COLS = 3
    tv_articles = get_tv_rotation(filtered_articles, size=6, cycle_seconds=refresh_sec if refresh_sec else 30)

    if tv_articles:
        for row_start in range(0, len(tv_articles), TV_COLS):
            row_items = tv_articles[row_start:row_start + TV_COLS]
            cols = st.columns(TV_COLS)
            for offset, (col, article) in enumerate(zip(cols, row_items)):
                with col:
                    render_tv_card(article, row_start + offset)
    else:
        st.info("सध्या दाखवण्यासाठी बातम्या उपलब्ध नाहीत.", icon=":material/info:")

    with st.expander(f"📊 संपूर्ण यादी व एक्सेल डाउनलोड (Full list & Excel export) — {len(filtered_articles)} बातम्या", icon=":material/table_chart:"):
        list_tab, excel_tab = st.tabs([f"📰 बातमी कार्ड्स ({len(ui_1hour_articles)})", f"📊 एक्सेल तक्ता ({len(filtered_articles)})"])
        with list_tab:
            render_cards_list(ui_1hour_articles, "मागील १ तासात नवीन बातम्या आलेल्या नाहीत.")
        with excel_tab:
            render_excel_view(filtered_articles)
else:
    # ---- CLASSIC VIEW: cards tab + Excel tab ----
    tab_cards, tab_excel = st.tabs([
        f"📰 बातमी कार्ड्स ({len(ui_1hour_articles)} बातम्या - १ तास)",
        f"📊 एक्सेल शिट तक्ता ({len(filtered_articles)} बातम्या - पूर्ण दिवस)"
    ])
    with tab_cards:
        st.caption("ℹ️ स्क्रीनवर फक्त मागील १ तासात आलेल्या ताज्या बातम्या दिसत आहेत.")
        render_cards_list(ui_1hour_articles, "मागील १ तासात नवीन बातम्या आलेल्या नाहीत. आजच्या सर्व बातम्या पाहण्यासाठी 'एक्सेल शिट तक्ता' टॅबवर जा.")
    with tab_excel:
        render_excel_view(filtered_articles)

# ============================================================
# FOOTER
# ============================================================
st.caption(
    "The Strelema News • Live Marathi Politics News Feed — "
    "Dailyhunt वरून मराठी राजकारणाच्या बातम्या सतत गोळा करून दाखवणारे लाइव्ह "
    "मॉनिटरिंग डॅशबोर्ड. TV wall मोड मोठ्या स्क्रीनवर न थांबता चालू ठेवण्यासाठी बनवला आहे."
)
