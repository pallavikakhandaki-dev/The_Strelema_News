import streamlit as st

# ============================================================
# PAGE CONFIG — must be the first Streamlit call, and runs once
# per app (this router file executes on every page view).
# ============================================================
st.set_page_config(
    page_title="The Strelema News - Marathi Politics",
    page_icon="📰",
    layout="wide"
)

# ============================================================
# CUSTOM CSS — TV WALL / BROADCAST STYLE
# Shared across both pages. (Colors/fonts come from
# .streamlit/config.toml theme; this only adds effects native
# widgets cannot do — glow pulses, the broadcast header, the
# thumbnail grid, and the full-screen kiosk layout.)
# ============================================================
st.markdown(
    """
    <style>
    /* ---- Full-screen, no page margins (kiosk look) ---- */
    [data-testid="stHeader"], [data-testid="stDecoration"] { display: none !important; }
    [data-testid="stAppViewContainer"], [data-testid="stMain"] { padding: 0 !important; }
    .block-container {
        padding: 0 !important;
        margin: 0 !important;
        max-width: 100% !important;
    }
    [data-testid="stVerticalBlock"] { gap: 0.3rem !important; }
    [data-testid="stElementContainer"] { margin: 0 !important; }

    /* Admin page opts back into normal readable spacing. */
    .st-key-admin_wrap {
        padding: 28px 40px 60px !important;
        max-width: 1100px;
        margin: 0 auto !important;
    }
    .st-key-admin_wrap [data-testid="stVerticalBlock"] { gap: 0.75rem !important; }
    .st-key-admin_wrap [data-testid="stElementContainer"] { margin-bottom: 0.5rem !important; }

    .live-dot, .live-dot-sm {
        background-color: #f43f5e;
        border-radius: 50%;
        display: inline-block;
        box-shadow: 0 0 8px #f43f5e;
        animation: pulse 1.5s infinite;
    }
    .live-dot-sm { height: 7px; width: 7px; margin-right: 6px; }
    @keyframes pulse {
        0% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(244, 63, 94, 0.7); }
        70% { transform: scale(1); box-shadow: 0 0 0 8px rgba(244, 63, 94, 0); }
        100% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(244, 63, 94, 0); }
    }

    /* ---- Broadcast header ---- */
    .bh-wrap {
        display: grid;
        grid-template-columns: 1fr auto 1fr;
        align-items: center;
        gap: 16px;
        padding: 10px 22px 14px;
    }
    .bh-live {
        display: inline-flex;
        align-items: center;
        gap: 7px;
        background: #dc2626;
        color: #fff;
        font-weight: 700;
        font-size: 13px;
        letter-spacing: 0.5px;
        padding: 7px 16px;
        border-radius: 5px;
        justify-self: start;
    }
    .bh-live-dot {
        height: 8px; width: 8px; background: #fff; border-radius: 50%;
        animation: pulse-white 1.4s infinite;
    }
    @keyframes pulse-white {
        0% { opacity: 1; } 50% { opacity: 0.3; } 100% { opacity: 1; }
    }
    .bh-center { text-align: center; }
    .bh-title {
        font-size: 34px;
        font-weight: 800;
        color: #b45309;
        letter-spacing: 1.5px;
        margin: 0;
        text-shadow: 0 0 16px rgba(180, 83, 9, 0.18);
    }
    .bh-divider {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 8px;
        margin: 6px 0 3px;
    }
    .bh-divider-line {
        height: 1px;
        width: 90px;
        background: linear-gradient(90deg, transparent, #b45309);
    }
    .bh-divider-line.right { background: linear-gradient(90deg, #b45309, transparent); }
    .bh-divider-dot { width: 5px; height: 5px; background: #b45309; transform: rotate(45deg); }
    .bh-subtitle {
        font-size: 12.5px;
        color: #92400e;
        letter-spacing: 0.4px;
    }
    .bh-right {
        display: flex;
        align-items: center;
        gap: 14px;
        justify-self: end;
        color: #475569;
        font-size: 13px;
    }
    .bh-sep { width: 1px; height: 18px; background: #d0d7de; }
    .bh-clock {
        color: #92400e;
        font-weight: 700;
        font-size: 17px;
        font-variant-numeric: tabular-nums;
    }

    /* ---- Home: 6-tile thumbnail grid ----
       Sized to the same calc(100vh - 112px) the detail panel uses, so the
       grid fills the real viewport (matters most in fullscreen/kiosk mode,
       where there's no browser chrome eating into the height) instead of
       stopping at a fixed tile height and leaving dead space below. ---- */
    .tv-grid-wrap {
        padding: 18px;
        height: calc(100vh - 112px);
        box-sizing: border-box;
    }
    .tv-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        grid-template-rows: repeat(2, 1fr);
        gap: 22px;
        height: 100%;
    }
    .tv-tile {
        position: relative;
        display: flex;
        flex-direction: column;
        text-decoration: none;
        background: #f6f8fa;
        border: 1px solid #d0d7de;
        border-radius: 10px;
        overflow: hidden;
    }
    .tv-tile-img {
        position: relative;
        width: 100%;
        flex: 1 1 auto;
        min-height: 0;
        background-size: contain;
        background-repeat: no-repeat;
        background-position: center;
        background-color: #000;
        display: flex;
        align-items: center;
        justify-content: center;
    }
    .tv-tile-empty { font-size: 30px; color: #3f4552; }
    .tv-tile-tag {
        position: absolute;
        top: 8px;
        left: 8px;
        color: #fff;
        font-size: 11px;
        font-weight: 700;
        padding: 3px 9px;
        border-radius: 3px;
        letter-spacing: 0.2px;
        max-width: calc(100% - 16px);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
        text-shadow: 0 1px 2px rgba(0,0,0,0.4);
    }
    .tv-tile-title {
        padding: 12px 14px 16px;
        color: #1f2328;
        font-size: 14.5px;
        font-weight: 600;
        line-height: 1.45;
    }

    /* ---- Detail spotlight (one article at a time): a fixed-size
       thumbnail card top-left with the category + title beside it
       ("hero" row), then the full article text below spanning the
       full width — matches the card layout: thumbnail | heading,
       then remaining content underneath. ---- */
    .tv-detail { display: none; }
    .tv-detail-panel {
        display: none;
        flex-direction: column;
        height: calc(100vh - 112px);
        background: #ffffff;
    }
    .tv-detail-panel.active { display: flex; }

    .tv-detail-hero {
        flex: 0 0 auto;
        display: flex;
        align-items: flex-start;
        gap: 26px;
        padding: 22px 4vw 0;
        box-sizing: border-box;
    }
    .tv-detail-media {
        flex: 0 0 auto;
        width: min(30vw, 380px);
        height: 208px;
        border-radius: 12px;
        overflow: hidden;
    }
    .tv-detail-img {
        width: 100%;
        height: 100%;
        background-size: cover;
        background-repeat: no-repeat;
        background-position: center;
        background-color: #f6f8fa;
    }
    .tv-detail-heading {
        flex: 1 1 auto;
        min-width: 0;
        display: flex;
        flex-direction: column;
        gap: 12px;
        padding-top: 6px;
    }
    .tv-detail-cat {
        display: inline-block;
        align-self: flex-start;
        color: #fff;
        font-size: 13px;
        font-weight: 700;
        padding: 4px 12px;
        border-radius: 4px;
        letter-spacing: 0.4px;
        flex-shrink: 0;
    }
    .tv-detail-title {
        font-size: clamp(20px, 2.2vw, 30px);
        font-weight: 800;
        color: #1f2328;
        line-height: 1.35;
        flex-shrink: 0;
    }
    /* Depletes over the article's on-screen duration — shows time left before it changes. */
    .tv-detail-progress-track {
        flex-shrink: 0;
        height: 4px;
        background: #e2e8f0;
        border-radius: 2px;
        overflow: hidden;
        margin-top: auto;
    }
    .tv-detail-progress-fill {
        height: 100%;
        width: 100%;
        background: #b45309;
        border-radius: 2px;
    }
    /* No manual scroll (no mouse/keyboard on the TV) — auto-paginated by JS instead. */
    .tv-detail-body-wrap {
        flex: 1 1 auto;
        min-height: 0;
        overflow: hidden;
        padding: 18px 4vw 28px;
        box-sizing: border-box;
    }
    .tv-detail-body {
        color: #334155;
        font-size: clamp(17px, 1.8vw, 23px);
        line-height: 1.65;
        text-align: justify;
        height: 100%;
        overflow: hidden;
    }
    </style>
    """,
    unsafe_allow_html=True
)

# ============================================================
# SHARED SESSION DEFAULTS — available regardless of which page
# is currently active, since both pages read/write these.
# ============================================================
st.session_state.setdefault("admin_authenticated", False)
st.session_state.setdefault("enable_auto_refresh_toggle", True)
st.session_state.setdefault("refresh_interval_select", "1.5 मिनिटे (90 sec)")

# ============================================================
# NAVIGATION
# position="hidden": no nav chrome on screen — the Home page is a
# kiosk view (no mouse/keyboard on the TV), and Admin is reached
# directly at its URL (see the note in app_pages/admin.py).
# ============================================================
pg = st.navigation(
    [
        st.Page("app_pages/home.py", title="मुख्यपृष्ठ (Home)", icon="📰", default=True, url_path="home"),
        st.Page("app_pages/admin.py", title="प्रशासन (Admin)", icon="🔐", url_path="admin"),
    ],
    position="hidden"
)
pg.run()
