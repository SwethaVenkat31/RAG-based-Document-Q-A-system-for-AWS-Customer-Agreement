"""
streamlit_app.py
Simple frontend that talks to the FastAPI backend over HTTP.
Run the backend first:  uvicorn main:app --reload   (from the app/ folder)
Then run this:          streamlit run streamlit_app.py   (from the frontend/ folder)
"""

import streamlit as st
import requests

API_URL = "http://localhost:8000"

st.set_page_config(page_title="AWS Agreement Q&A", layout="wide")
st.title("AWS Customer Agreement — Document Q&A")

tab1, tab2 = st.tabs(["Chat", "Analytics"])

with tab1:
    st.subheader("Ask a question about the AWS Customer Agreement")

    if st.button("Ingest document (run once)"):
        with st.spinner("Processing and embedding the document..."):
            res = requests.post(f"{API_URL}/ingest")
            if res.status_code == 200:
                st.success(res.json()["message"] + f" ({res.json()['total_chunks']} chunks created)")
            else:
                st.error(res.json().get("detail", "Ingestion failed."))

    query = st.text_input("Your question:")
    if st.button("Ask") and query:
        with st.spinner("Thinking..."):
            res = requests.post(f"{API_URL}/ask", json={"query": query})
            if res.status_code == 200:
                data = res.json()
                st.markdown(f"**Answer:** {data['answer']}")
                if data["found_in_context"]:
                    st.caption(f"Source section(s): {', '.join(data['source_sections'])}")
                st.caption(f"Response time: {data['latency_ms']} ms")
            else:
                st.error(res.json().get("detail", "Something went wrong."))

with tab2:
    st.subheader("Usage Analytics")
    if st.button("Refresh analytics"):
        res = requests.get(f"{API_URL}/analytics")
        if res.status_code == 200:
            data = res.json()
            col1, col2 = st.columns(2)
            col1.metric("Total queries logged", data["total_queries_logged"])
            col2.metric("Average latency (ms)", data["average_latency_ms"])

            st.markdown("**Most frequently asked questions**")
            st.table(data["most_frequent_questions"])

            st.markdown("**Queries with no answer found in context**")
            st.table(data["queries_with_no_answer_found"])
        else:
            st.error("Could not load analytics.")
