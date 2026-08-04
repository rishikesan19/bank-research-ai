"""Streamlit UI; all RAG logic remains in FastAPI."""

import contextlib
import json
import os
import uuid

import httpx
import streamlit as st

from bank_research_ai.frontend_client import APIConfigurationError, protected_request

API_URL = st.sidebar.text_input(
    "API URL", os.getenv("API_BASE_URL", os.getenv("API_URL", "http://localhost:8000"))
)
BANKS = {
    "Barclays": "barclays",
    "HSBC Holdings": "hsbc",
    "Lloyds Banking Group": "lloyds",
    "NatWest Group": "natwest",
    "Standard Chartered": "standard_chartered",
}

st.set_page_config(page_title="BankResearch AI", page_icon="🏦", layout="wide")
st.title("BankResearch AI")
st.caption("Evidence-grounded research across annual reports (2023–2025)")

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "messages" not in st.session_state:
    st.session_state.messages = []

try:
    health = httpx.get(f"{API_URL}/health", timeout=2)
    st.sidebar.success("API online" if health.is_success else "API degraded")
except httpx.HTTPError:
    st.sidebar.error("API offline")

selected_names = st.sidebar.multiselect("Banks", list(BANKS))
years = st.sidebar.multiselect("Years", [2023, 2024, 2025])
include_all = st.sidebar.checkbox(
    "Include all banks and years", value=not selected_names and not years
)

if st.sidebar.button("Reset session"):
    with contextlib.suppress(httpx.HTTPError, APIConfigurationError):
        protected_request(
            "DELETE", f"{API_URL}/api/v1/sessions/{st.session_state.session_id}", timeout=5
        )
    st.session_state.session_id = str(uuid.uuid4())
    st.session_state.messages = []
    st.rerun()

st.sidebar.markdown("**Try asking**")
for example in (
    "Compare Barclays and NatWest CET1 ratios in 2024.",
    "How did Lloyds' net interest income change between 2023 and 2025?",
    "What major credit risks did Standard Chartered discuss in 2025?",
):
    st.sidebar.caption(example)

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if question := st.chat_input("Ask about the annual reports"):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    payload = {
        "question": question,
        "companies": [] if include_all else [BANKS[name] for name in selected_names],
        "years": [] if include_all else years,
        "session_id": st.session_state.session_id,
        "include_evidence": True,
    }
    with st.chat_message("assistant"):
        try:
            with st.spinner("Researching annual reports…"):
                response = protected_request(
                    "POST", f"{API_URL}/api/v1/chat", json=payload, timeout=180
                )
                response.raise_for_status()
                data = response.json()
            st.markdown(data["answer"])
            for warning in data["warnings"]:
                st.warning(warning)
            if data.get("calculation"):
                with st.expander("Calculation details"):
                    st.json(data["calculation"])
            with st.expander("Sources and retrieved evidence"):
                for evidence in data.get("evidence", []):
                    metadata = evidence["metadata"]
                    st.markdown(
                        f"**{metadata['company']} · {metadata['report_year']} · "
                        f"page {metadata['page_start']} · score {evidence['score']:.3f}**"
                    )
                    st.text(evidence["page_content"][:1200])
            answer = data["answer"]
        except APIConfigurationError as exc:
            answer = str(exc)
            st.error(answer)
        except (httpx.HTTPError, json.JSONDecodeError) as exc:
            answer = f"API request failed: {exc}"
            st.error(answer)
    st.session_state.messages.append({"role": "assistant", "content": answer})
