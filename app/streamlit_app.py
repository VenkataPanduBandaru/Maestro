"""Maestro Streamlit app (local run against DEV Snowflake). UNVERIFIED against a live account.

Run: streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from maestro.analyst import ask_analyst
from maestro.config import Config
from maestro.connect import analyst_post, local_runner
from maestro.documents import extract_text
from maestro.ingest import collect, load
from maestro.pipeline import answer_question
from maestro.report import build_report_definition, parse_requirement, pipeline_skeleton, questions_for_report
from maestro.sql_optimizer import extract_parts
from maestro.store import approve_query, save_request, user_history

cfg = Config()
st.set_page_config(page_title="Maestro", layout="wide")


@st.cache_resource
def runner():
    return local_runner()


def analyst_fn(q: str):
    model = f"@{cfg.fq('MAESTRO_SEMANTIC_STAGE')}/maestro_semantic_model.yaml"
    return ask_analyst(analyst_post(runner()), model, q)


USER = os.environ.get("MAESTRO_SF_USER", "unknown")
page = st.sidebar.radio("Page", ["Submit", "Results", "Review queue", "Knowledge base", "Evaluation"])


def show_result(res) -> None:
    st.write(f"Status: **{res.status}**")
    if res.clarification:
        st.warning(res.clarification)
    if res.error:
        st.error(res.error)
    if res.interpretation:
        st.write(res.interpretation)
    if res.rows:
        df = pd.DataFrame(res.rows)
        st.dataframe(df)
        num = df.select_dtypes("number").columns
        if len(df.columns) >= 2 and len(num) >= 1 and len(df) > 1:  # chart from result shape
            x = [c for c in df.columns if c not in num][:1] or [df.columns[0]]
            st.bar_chart(df.set_index(x[0])[num[0]])
    if res.final_sql:
        with st.expander("SQL"):
            st.code(res.final_sql, language="sql")
            for p in extract_parts(res.final_sql):
                st.caption(p.name)
                st.code(p.sql, language="sql")
    if res.rewritten_prompt:
        st.caption(f"Rewritten prompt: {res.rewritten_prompt}")
    if res.sources:  # NFR-8
        with st.expander("Sources used"):
            for s in res.sources:
                st.write(f"**{s['source_file']}** ({s['collection']}): {s['text'][:300]}")


if page == "Submit":
    st.title("Maestro")
    use_rag = st.toggle("Use RAG prompt rewriting", value=True)
    q = st.text_area("Business question")
    if st.button("Ask") and q.strip():
        res = answer_question(runner(), analyst_fn, q.strip(), cfg, use_rag)
        save_request(runner(), cfg, res, USER)
        st.session_state["last"] = res
        show_result(res)
    st.subheader("Or upload a requirement document")
    up = st.file_uploader("PDF, DOCX or text", type=["pdf", "docx", "txt", "md"])
    if up and st.button("Parse document"):
        text = extract_text(up.getvalue(), up.name)
        try:
            st.session_state["parsed"] = parse_requirement(runner(), cfg, text)
        except ValueError as e:
            st.error(f"Could not parse the document: {e}")
    parsed = st.session_state.get("parsed")
    if parsed:
        st.json(parsed.fields)
        if parsed.low_confidence:
            st.warning("Low confidence, please check: " + ", ".join(parsed.low_confidence))
        if st.button("Confirm and generate report"):
            visuals = []
            for question in questions_for_report(parsed):
                res = answer_question(runner(), analyst_fn, question, cfg, use_rag)
                save_request(runner(), cfg, res, USER)
                visuals.append({"question": question, "sql": res.final_sql, "status": res.status})
            definition = build_report_definition(parsed, visuals)
            st.download_button("Download report definition", definition, "report_definition.json")
            first = next((v["sql"] for v in visuals if v["sql"]), None)
            if first:
                st.code(pipeline_skeleton(parsed.fields["report_name"]["value"], first, cfg), language="sql")

elif page == "Results":
    res = st.session_state.get("last")
    show_result(res) if res else st.info("Ask a question first.")
    st.subheader("History")
    st.dataframe(pd.DataFrame(user_history(runner(), cfg, USER)))

elif page == "Review queue":
    rows = runner().run(
        f"SELECT q.REQUEST_ID, q.REASON, r.QUESTION, r.ANALYST_SQL FROM {cfg.fq('REVIEW_QUEUE')} q "
        f"JOIN {cfg.fq('REQUESTS')} r USING (REQUEST_ID) WHERE q.STATE = 'OPEN' ORDER BY q.CREATED_AT")
    for r in rows:
        with st.expander(f"{r['QUESTION']} ({r['REASON']})"):
            sql = st.text_area("SQL", r["ANALYST_SQL"] or "", key=f"sql{r['REQUEST_ID']}")
            if st.button("Approve", key=f"ok{r['REQUEST_ID']}"):
                approve_query(runner(), cfg, r["REQUEST_ID"], r["QUESTION"], sql, USER)
                st.success("Approved. Re-ingest with examples to add it to the knowledge base.")
    if not rows:
        st.info("Queue is empty.")

elif page == "Knowledge base":
    st.title("Knowledge base")
    with_ex = st.checkbox("Include approved examples", value=False)
    if st.button("Re-ingest sample documents"):
        chunks = collect(Path("data/docs"), cfg, with_ex)
        load(runner(), cfg, chunks)
        st.success(f"Loaded {len(chunks)} chunks")
    st.dataframe(pd.DataFrame(runner().run(
        f"SELECT SOURCE_FILE, COLLECTION, COUNT(*) AS CHUNKS FROM {cfg.fq('KB_CHUNKS')} GROUP BY 1, 2")))

else:
    st.title("Evaluation")
    f = Path("docs/evaluation_results.md")
    st.markdown(f.read_text(encoding="utf-8") if f.exists() else "No run yet. Run `python -m eval.run_eval`.")
