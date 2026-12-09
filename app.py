"""Streamlit UI: upload an Excel of reviews, run the analysis, preview the sheets, download the report."""

from __future__ import annotations

import io

import pandas as pd
import streamlit as st

from review_intelligence.analyzer import ReviewAnalyzer, ReviewInput
from review_intelligence.cache import open_cache
from review_intelligence.config import DEFAULT_TAXONOMY_PATH, Settings
from review_intelligence.excel_io import build_sheets, read_reviews, write_results
from review_intelligence.llm import LLMClient
from review_intelligence.taxonomy import load_taxonomy

st.set_page_config(page_title="Review Intelligence Agent", page_icon="📊", layout="wide")


@st.cache_resource
def get_analyzer() -> ReviewAnalyzer:
    settings = Settings.from_env()
    return ReviewAnalyzer(LLMClient(settings, cache=open_cache(settings.cache_path, settings.redis_url)), load_taxonomy(DEFAULT_TAXONOMY_PATH))


settings = Settings.from_env()
st.title("AI Review Sentiment & Attribute-Level Intelligence")
st.caption(f"Model: `{settings.model}` at `{settings.base_url}` · Taxonomy: `{DEFAULT_TAXONOMY_PATH.name}`")

bulk_tab, single_tab = st.tabs(["Bulk analysis (Excel)", "Single review"])

with bulk_tab:
    uploaded = st.file_uploader("Input Excel (columns: Review ID, Review Text, Brand Name, Business Name, Business Category, ...)", type=["xlsx"])
    if uploaded and st.session_state.get("uploaded_id") != uploaded.file_id:  # a new file: previous results no longer apply
        st.session_state["uploaded_id"] = uploaded.file_id
        st.session_state.pop("sheets", None)
        st.session_state.pop("report", None)
    if uploaded and st.button("Analyse reviews", type="primary"):
        try:
            reviews = read_reviews(uploaded)
        except ValueError as exc:
            st.error(str(exc))
            st.stop()
        progress = st.progress(0.0, text=f"0 / {len(reviews)}")
        analyses = get_analyzer().analyze_many(
            reviews, on_progress=lambda done, total, r: progress.progress(done / total, text=f"{done} / {total} · {r.review.review_id}: {r.status}")
        )
        st.session_state["sheets"] = build_sheets(analyses)
        buffer = io.BytesIO()
        write_results(analyses, buffer)
        st.session_state["report"] = buffer.getvalue()

    if "sheets" in st.session_state:
        sheets: dict[str, pd.DataFrame] = st.session_state["sheets"]
        summary = sheets["Review Summary"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Reviews", len(summary))
        c2.metric("Success", int((summary["Status"] == "Success").sum()))
        c3.metric("Partial / Failed", int((summary["Status"] != "Success").sum()))
        c4.metric("Attribute rows", len(sheets["Attribute Sentiment"]))
        st.download_button("Download report (.xlsx)", st.session_state["report"], "review_intelligence_report.xlsx")
        for name, tab in zip(sheets, st.tabs(list(sheets)), strict=True):
            tab.dataframe(sheets[name], width="stretch", hide_index=True)

with single_tab:
    with st.form("single"):
        text = st.text_area("Review text", "The staff were very friendly and helpful. The service was quick, but the waiting area was not clean. Prices are also slightly expensive.")
        col1, col2, col3 = st.columns(3)
        business = col1.text_input("Business name", "Apollo Pharmacy - T Nagar")
        brand = col2.text_input("Brand name", "Apollo Pharmacy")
        category = col3.text_input("Business category", "Pharmacy")
        rating = st.slider("Star rating", 1, 5, 3)
        submitted = st.form_submit_button("Analyse", type="primary")
    if submitted:
        result = get_analyzer().analyze(ReviewInput("ADHOC", text, brand, business, category, star_rating=rating))
        if result.review_level:
            level = result.review_level
            st.subheader(f"Overall: {level.overall_sentiment} ({level.overall_confidence:.0%})")
            st.write(level.customer_experience)
            st.json(level.model_dump())
        if result.attributes:
            st.dataframe(
                pd.DataFrame([{"Attribute": a.attribute.name, "Group": a.attribute.parent, **a.sentiment.model_dump(exclude={"attribute", "parent_attribute"})} for a in result.attributes]),
                width="stretch", hide_index=True,
            )
        if result.error:
            st.error(result.error)
