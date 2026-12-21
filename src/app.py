"""Phase 7: a small web page for asking questions. It talks to the API (src/api.py).

Run:  streamlit run src/app.py
"""
import requests
import streamlit as st

import config

st.set_page_config(page_title="Weight Loss Evidence")
st.title("Weight loss: what does the research say?")
st.caption("Answers come only from open-access systematic reviews, meta-analyses and guidelines. "
           "Ask in English. Not medical advice.")

with st.form("ask"):
    question = st.text_input("Your question", placeholder="Does intermittent fasting help with weight loss?",
                             max_chars=config.MAX_QUESTION_CHARS)
    submitted = st.form_submit_button("Ask")

if submitted and len(question.strip()) >= 3:
    try:
        with st.spinner("Searching the reviews and writing an answer..."):
            response = requests.post(f"{config.API_URL}/ask", json={"question": question}, timeout=320)
            response.raise_for_status()
    except requests.RequestException:
        st.error("Could not get an answer. Check that the API and Ollama are running.")
        st.stop()
    result = response.json()
    if result["refused"]:
        st.warning(result["answer"])
    else:
        st.markdown(result["answer"])
        if result["unconfirmed"]:
            st.caption(config.UNCONFIRMED_NOTE)
    if result["sources"]:
        st.subheader("Sources")
        for s in result["sources"]:
            st.markdown(f"**[{s['n']}]** [{s['title']}]({s['url']}) ({s['year']})")
    st.info(result["disclaimer"])
