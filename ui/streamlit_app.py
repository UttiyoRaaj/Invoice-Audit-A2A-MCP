import streamlit as st
import json
import os
from datetime import datetime
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config.logger import get_logger
from lgflow import query_invoices, discover_agents_and_tools
from agents.rag_agents.indexing_agent import IndexingAgent

ui_logger = get_logger("UI", log_type="ui")

# ─────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="AI Invoice Auditor",
    page_icon="🜲",
    layout="wide"
)

ui_logger.info("Streamlit UI started")

# ─────────────────────────────────────────────
# GLOBAL STYLES
# ─────────────────────────────────────────────
st.markdown("""
<style>
.block-container { padding-top: 2rem; }

.chat-bubble {
    padding: 12px 16px;
    border-radius: 16px;
    margin-bottom: 10px;
    max-width: 75%;
    font-size: 15px;
}

.user-bubble { background-color: #DCF8C6; margin-left: auto; }
.agent-bubble { background-color: #F1F0F0; margin-right: auto; }

.chat-row { display: flex; }

.status-box {
    padding: 10px;
    border-radius: 10px;
    font-weight: bold;
    text-align: center;
}

.card {
    padding: 15px;
    border-radius: 12px;
    background-color: #fafafa;
    box-shadow: 0px 2px 6px rgba(0,0,0,0.05);
}
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────
# PATHS
# ─────────────────────────────────────────────
REPORTS_DIR = "outputs/reports"

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────
def fetch_invoice_list():
    if not os.path.exists(REPORTS_DIR):
        return []
    return [f for f in os.listdir(REPORTS_DIR) if f.endswith(".json")]


def fetch_invoice_report(filename):
    try:
        with open(os.path.join(REPORTS_DIR, filename), "r") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def load_existing_feedback(filename):
    safe = filename.replace(".", "_")
    path = f"data/feedback/{safe}_feedback.json"
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return None


def save_feedback(filename, payload):
    os.makedirs("data/feedback", exist_ok=True)
    safe = filename.replace(".", "_")
    path = f"data/feedback/{safe}_feedback.json"

    with open(path, "w") as f:
        json.dump(payload, f, indent=2)

    # Index the feedback for QnA
    indexer = IndexingAgent()
    indexer.index_feedback(filename, payload)

    return path


# ─────────────────────────────────────────────
# STATUS BADGE
# ─────────────────────────────────────────────
def status_badge(status):
    colors = {
        "approved": ("✔️ Approved", "#d4edda"),
        "rejected": ("✖️ Rejected", "#f8d7da"),
        "manual_review": ("⚠️ Manual Review", "#fff3cd"),
        "flagged": ("⚠️ Flagged", "#ffeeba"),
        "auto_approved": ("⚡ Auto Approved", "#d1ecf1")
    }

    if not status:
        status = "unknown"

    label, bg = colors.get(status.lower(), ("❓ Unknown", "#e2e3e5"))

    st.markdown(
        f'<div class="status-box" style="background:{bg};">{label}</div>',
        unsafe_allow_html=True
    )


# ─────────────────────────────────────────────
# MAIN UI
# ─────────────────────────────────────────────
st.title("🜲 AI Invoice Auditor")
st.caption("Agentic AI-Powered Multilingual Invoice Validation System")
st.divider()

tab1, tab2 = st.tabs(["📋 Report & Review", "🗪 Q&A"])

# ══════════════════════════════════════════════
# TAB 1: REPORT
# ══════════════════════════════════════════════
with tab1:

    invoice_files = fetch_invoice_list()

    if not invoice_files:
        st.warning("No invoices found")
        st.stop()

    selected_file = st.selectbox("Select Invoice", invoice_files)

    report = fetch_invoice_report(selected_file)
    feedback = load_existing_feedback(selected_file)

    structured = report.get("structured_data", {})
    validation = report.get("validation_report", {})

    ai_status = validation.get("status", "unknown")
    human_status = feedback.get("human_decision") if feedback else None

    col1, col2, col3 = st.columns(3)

    with col1:
        st.subheader("Vendor")
        st.write(structured.get("vendor_name", "N/A"))

    with col2:
        st.subheader("Invoice Info")
        st.write(f"Invoice No: {structured.get('invoice_number', 'N/A')}")
        st.write(f"Invoice Date: {structured.get('invoice_date', 'N/A')}")
        st.write(f"Currency: {structured.get('currency', 'N/A')}")
        st.write(f"Total: {structured.get('total_amount', 'N/A')}")

    with col3:
        st.subheader("Status")
        st.markdown("**AI Decision**")
        status_badge(ai_status)

        if human_status:
            st.markdown("**Human Decision**")
            status_badge(human_status)

    st.info(f"AI: {ai_status} | Human: {human_status or 'Not reviewed'}")

    st.caption(f"Confidence: {round(report.get('translation_confidence', 1.0), 2)}")

    st.divider()

    st.subheader("Line Items")
    st.dataframe(structured.get("line_items", []), use_container_width=True)

    st.divider()

    colL, colR = st.columns(2)

    with colL:
        st.subheader("Errors")
        for e in validation.get("errors", []):
            st.error(e)

    with colR:
        st.subheader("Warnings")
        for w in validation.get("warnings", []):
            st.warning(w)

    st.divider()

    # ───────────── DECISION FORM ─────────────
    st.subheader("Auditor Decision")

    reverse_map = {
        "approved": "Approve",
        "rejected": "Reject",
        "manual_review": "Manual Review"
    }

    initial_notes = feedback.get("notes", "") if feedback else ""
    initial_decision = reverse_map.get(human_status, "Approve")

    decision_options = ["Approve", "Reject", "Manual Review"]

    with st.form("decision_form"):
        notes = st.text_area("Notes", value=initial_notes)

        decision = st.radio(
            "Decision",
            decision_options,
            horizontal=True,
            index=decision_options.index(initial_decision)
        )

        if st.form_submit_button("Submit"):
            decision_map = {
                "Approve": "approved",
                "Reject": "rejected",
                "Manual Review": "manual_review"
            }

            payload = {
                "filename": selected_file,
                "timestamp": datetime.now().isoformat(),
                "human_decision": decision_map[decision],
                "notes": notes
            }

            save_feedback(selected_file, payload)

            st.success("Feedback saved")
            st.rerun()

# ══════════════════════════════════════════════
# TAB 2: CHAT
# ══════════════════════════════════════════════
with tab2:
    
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    if "latest_evaluation" not in st.session_state:
        st.session_state.latest_evaluation = {}

    if st.button("Clear Chat"):
        st.session_state.chat_history = []
        st.session_state.latest_evaluation = {}
        st.rerun()

    query = st.chat_input("Ask about invoices...")

    if query:
        st.session_state.chat_history.append({"role": "user", "content": query})

        with st.spinner("Thinking..."):
            result = query_invoices(query)

            answer = result.get("answer", "No answer found")
            evaluation = result.get("evaluation", {})

        st.session_state.chat_history.append({"role": "assistant", "content": answer})
        st.session_state.latest_evaluation = evaluation

    for msg in st.session_state.chat_history:
        bubble = "user-bubble" if msg["role"] == "user" else "agent-bubble"
        align = "flex-end" if msg["role"] == "user" else "flex-start"

        st.markdown(f"""
        <div class="chat-row" style="justify-content:{align};">
            <div class="chat-bubble {bubble}">
                {msg["content"]}
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.divider()
    discovery = discover_agents_and_tools()
    with st.expander("Agent & Tool Discovery"):
        st.write("**Registered tools:**")
        st.write(discovery.get("tools", []))
        st.write("**Registered A2A agents:**")
        st.write(discovery.get("agents", []))

    st.subheader("Response Evaluation")

    eval_data = st.session_state.get("latest_evaluation", {})

    if eval_data:
        retrieval = eval_data.get("retrieval", {})
        reflection = eval_data.get("reflection", {})

        st.markdown(f"""
        <div class="card">
            <b>Reflection Evaluation</b><br>
            Relevance: {reflection.get('relevance', 'N/A')}<br>
            Groundedness: {reflection.get('groundedness', 'N/A')}<br>
            Context Usage: {reflection.get('context_usage', 'N/A')}<br>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.info("No evaluation yet.")
