import os, subprocess, sys
from pathlib import Path
import streamlit as st

# On Streamlit Cloud, the API key comes from the app's secrets (must be set before importing ask)
try:
    if "GEMINI_API_KEY" in st.secrets:
        os.environ["GEMINI_API_KEY"] = st.secrets["GEMINI_API_KEY"]
except Exception:
    pass  # running locally: the key comes from .env

# The database isn't committed to Git, so build it on first run
if not Path("data/subscriptions.db").exists():
    Path("data").mkdir(exist_ok=True)
    subprocess.run([sys.executable, "seed_db.py"], check=True)

import pandas as pd
from ask import answer, get_schema, MAX_ROWS

MAX_QUESTIONS = 20  # per browser session, protects the free API quota

st.set_page_config(page_title="Text-to-SQL Assistant", page_icon="🗃️")
st.title("Text-to-SQL Assistant")
st.caption("Ask plain-English questions about a synthetic subscription-orders database "
           "modelled on Salesforce-to-Oracle order flows.")

with st.expander("Example questions"):
    st.markdown("- How many orders failed to sync?\n"
                "- Which city has the most failed orders?\n"
                "- What is our churn rate?\n"
                "- How many customers have churned?\n"
                "- Delete all failed orders. *(should be refused)*")

with st.expander("Database schema"):
    st.code(get_schema(), language="sql")

st.session_state.setdefault("count", 0)
question = st.text_input("Your question", max_chars=300)

if st.button("Ask") and question.strip():
    if st.session_state.count >= MAX_QUESTIONS:
        st.warning("Demo limit reached for this session. Please try again later.")
        st.stop()
    st.session_state.count += 1

    with st.spinner("Writing SQL..."):
        try:
            res = answer(question)
        except RuntimeError as e:
            st.error(str(e))
            st.stop()

    if res["status"] == "ok":
        st.subheader("Generated SQL")
        st.code(res["sql"], language="sql")
        st.subheader("Result")
        st.dataframe(pd.DataFrame(res["rows"], columns=res["columns"]), use_container_width=True)
        if res["truncated"]:
            st.info(f"Showing the first {MAX_ROWS} rows.")
        if res["attempts"] > 1:
            st.caption(f"Self-corrected after {res['attempts']} attempts.")
    elif res["status"] == "cannot_answer":
        st.warning(f"Can't answer that from this data: {res['message']}")
    elif res["status"] == "blocked":
        st.error(f"Blocked for safety: {res['message']}")
    else:
        st.error(f"SQL error: {res['message']}")