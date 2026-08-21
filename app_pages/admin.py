import streamlit as st
from datetime import datetime
from excel_exporter import generate_excel_bytes, generate_csv_bytes, prepare_articles_dataframe
from news_accumulator import get_all_accumulated_today_articles

# ============================================================
# ADMIN — a real page (not part of the kiosk cycle). Reached at
# this app's /admin URL, since Home intentionally shows no nav
# chrome or admin link (kept fully bare for the TV).
# ============================================================
ADMIN_PASSWORD = st.secrets.get("admin", {}).get("password", "")

with st.container(key="admin_wrap"):
    st.title("🔐 प्रशासन (Admin)")

    if not st.session_state.admin_authenticated:
        st.caption("पुढे जाण्यासाठी पासवर्ड टाका.")
        pwd = st.text_input("पासवर्ड (Password)", type="password", key="admin_pwd_input")
        if st.button("लॉगिन करा (Login)", type="primary", icon=":material/login:"):
            if not ADMIN_PASSWORD:
                st.warning(
                    "अ‍ॅडमिन पासवर्ड सेट केलेला नाही. `.streamlit/secrets.toml` मध्ये "
                    '`[admin]` आणि `password = "..."` जोडा.',
                    icon=":material/warning:"
                )
            elif pwd == ADMIN_PASSWORD:
                st.session_state.admin_authenticated = True
                st.rerun()
            else:
                st.error("चुकीचा पासवर्ड (Incorrect password)", icon=":material/error:")
        st.stop()

    # ---- Authenticated from here on ----
    top_l, top_r = st.columns([5, 1])
    with top_r:
        if st.button("🔓 लॉगआउट (Logout)", icon=":material/logout:", width="stretch"):
            st.session_state.admin_authenticated = False
            st.rerun()

    st.divider()

    st.subheader("⚙️ सेटिंग्ज (Settings)")
    st.toggle("ऑटो-रिफ्रेश चालू ठेवा (Auto refresh)", key="enable_auto_refresh_toggle")
    st.selectbox(
        "रिफ्रेशचा कालावधी (Interval):",
        ["1.5 मिनिटे (90 sec)", "2 मिनिटे (120 sec)", "1 मिनिट (60 sec)", "30 सेकंद (30 sec)", "रिफ्रेश बंद (Off)"],
        key="refresh_interval_select"
    )
    st.caption("Home पानावरील बातम्या दर एवढ्या वेळाने आपोआप अपडेट होतात.")

    st.divider()

    st.subheader("📊 आजच्या सर्व बातम्यांचा डेटा तक्ता (Excel table view)")
    st.caption("येथे आजच्या सर्व बातम्यांची शीर्षके आणि लिंक्स तक्त्याच्या स्वरूपात पाहू शकता तसेच एक्सेल फाईल डाऊनलोड करू शकता.")

    articles = get_all_accumulated_today_articles()
    unique_articles = {}
    for article in articles:
        url = article.get("url", "")
        if url and url not in unique_articles:
            unique_articles[url] = article
    filtered_articles = list(unique_articles.values())

    if not filtered_articles:
        st.info("तक्त्यामध्ये दर्शवण्यासाठी कोणतीही बातमी उपलब्ध नाही.", icon=":material/info:")
    else:
        df_display = prepare_articles_dataframe(filtered_articles)

        with st.container(horizontal=True):
            st.download_button(
                label="📊 एक्सेल फाईल डाऊनलोड करा (.xlsx)",
                data=generate_excel_bytes(filtered_articles),
                file_name=f"Marathi_Politics_News_{datetime.now().strftime('%Y-%m-%d')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                icon=":material/download:",
                width="stretch"
            )
            st.download_button(
                label="📄 CSV फाईल डाऊनलोड करा (.csv)",
                data=generate_csv_bytes(filtered_articles),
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
