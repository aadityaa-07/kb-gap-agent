import os
import re
import json
import streamlit as st
from agent.graph import build_agent

st.set_page_config(page_title="KB Gap Detection & Drafting Agent", layout="wide")

# Inject Twilight Glassmorphism Theme (#0B1B32, #0D1E4C, #26415E, #83A6CE, #C48CB3, #E5C9D7)
st.markdown("""
<style>
    /* 1. Twilight Gradient Background */
    [data-testid="stAppViewContainer"] {
        background: linear-gradient(135deg, #0B1B32 0%, #0D1E4C 32%, #26415E 65%, #83A6CE 88%, #C48CB3 100%);
        background-attachment: fixed;
        color: #E5C9D7;
    }

    /* Frosted Top Header */
    [data-testid="stHeader"] {
        background: rgba(11, 27, 50, 0.25);
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
    }

    /* 2. Frosted Glass Sidebar (#0D1E4C) */
    [data-testid="stSidebar"] {
        background: rgba(13, 30, 76, 0.58) !important;
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
        border-right: 1px solid rgba(229, 201, 215, 0.22);
    }

    /* 3. Glassmorphism Cards, Metrics & Expanders (#26415E + #E5C9D7 border) */
    [data-testid="stMetric"],
    [data-testid="stExpander"],
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(38, 65, 94, 0.42);
        backdrop-filter: blur(14px);
        -webkit-backdrop-filter: blur(14px);
        border: 1px solid rgba(229, 201, 215, 0.28) !important;
        border-radius: 16px !important;
        padding: 14px 18px;
        box-shadow: 0 8px 32px rgba(11, 27, 50, 0.45);
    }

    /* Nested metrics inside bordered cards stay clean without double-padding */
    div[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stMetric"] {
        background: rgba(13, 30, 76, 0.45);
        padding: 12px 14px;
    }

    /* 4. Typography & Accents */
    h1, h2, h3 {
        color: #FFFFFF !important;
        text-shadow: 0 2px 10px rgba(11, 27, 50, 0.45);
    }
    [data-testid="stCaptionContainer"] {
        color: #E5C9D7 !important;
        opacity: 0.9;
    }
    [data-testid="stMetricLabel"] {
        color: #83A6CE !important;
        font-weight: 600;
    }
    [data-testid="stMetricValue"] {
        color: #E5C9D7 !important;
    }

    /* 5. Primary & Download Glass Buttons (#C48CB3 -> #83A6CE) */
    .stButton > button,
    .stDownloadButton > button {
        background: linear-gradient(135deg, rgba(196, 140, 179, 0.9), rgba(131, 166, 206, 0.9)) !important;
        color: #0B1B32 !important;
        font-weight: 700 !important;
        border: 1px solid rgba(229, 201, 215, 0.55) !important;
        border-radius: 12px !important;
        backdrop-filter: blur(8px);
        transition: all 0.25s ease;
    }
    .stButton > button:hover,
    .stDownloadButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(196, 140, 179, 0.45);
        border-color: #FFFFFF !important;
    }

    /* 6. Glass Tabs & Code Surfaces */
    .stTabs [data-baseweb="tab-list"] {
        background: rgba(11, 27, 50, 0.45);
        border-radius: 12px;
        padding: 4px;
        border: 1px solid rgba(229, 201, 215, 0.2);
    }
    .stTabs [data-baseweb="tab"] {
        color: #83A6CE;
    }
    .stTabs [aria-selected="true"] {
        background: rgba(196, 140, 179, 0.35) !important;
        color: #FFFFFF !important;
        border-radius: 8px;
    }
    pre, code {
        background: rgba(11, 27, 50, 0.72) !important;
        border: 1px solid rgba(131, 166, 206, 0.28) !important;
        border-radius: 10px !important;
    }
</style>
""", unsafe_allow_html=True)

st.title("Self-Healing Knowledge Base Agent")
st.caption("Detects emerging support gaps from ticket logs, audits existing docs, and drafts Indian-consumer-ready articles + FAQ widgets.")

# Sidebar Configuration
with st.sidebar:
    st.header("Configuration")
    raw_key = st.text_input("Google Gemini API Key", type="password", value=os.getenv("GOOGLE_API_KEY", ""))
    # Strip any hidden Unicode directional characters (e.g., \u2069) on paste
    clean_key = re.sub(r"[^\x21-\x7E]", "", raw_key)
    if clean_key:
        os.environ["GOOGLE_API_KEY"] = clean_key

    handle_threshold = st.slider("High Handle Time Threshold (sec)", 300, 1200, 600, step=60)

    st.divider()
    st.subheader("Test Scenarios")
    scenario = st.radio(
        "Select Input Batch:",
        [
            "Sample Production Batch (8 Tickets)",
            "Safe-Failure Test: No Gaps / Healthy Batch",
            "Upload Custom JSON Batch"
        ]
    )

    uploaded_file = None
    if scenario == "Upload Custom JSON Batch":
        uploaded_file = st.file_uploader("Upload tickets JSON", type=["json"])

# Load Selected Ticket Data
tickets_data = []
if scenario == "Sample Production Batch (8 Tickets)":
    with open("data/tickets_sample.json", "r", encoding="utf-8") as f:
        tickets_data = json.load(f)
elif scenario == "Safe-Failure Test: No Gaps / Healthy Batch":
    tickets_data = [
        {
            "ticket_id": "TKT-999",
            "customer_query": "How do I pause my UPI Autopay mandate?",
            "agent_notes": "Shared KB link.",
            "resolution_summary": "Resolved via KB.",
            "kb_search_queries": ["pause autopay"],
            "kb_helpful": True,
            "handle_time_sec": 120
        }
    ]
elif uploaded_file is not None:
    tickets_data = json.load(uploaded_file)

# Preview Input & Existing KB
with st.expander("Inspect Input Tickets & Existing Knowledge Base", expanded=False):
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**Loaded Tickets ({len(tickets_data)})**")
        st.json(tickets_data)
    with col2:
        st.markdown("**Indexed KB Articles (`data/existing_kb/`)**")
        for fname in sorted(os.listdir("data/existing_kb")):
            with open(os.path.join("data/existing_kb", fname), "r", encoding="utf-8") as f:
                st.markdown(f"**`{fname}`**")
                st.code(f.read(), language="markdown")

# Run Agent Button
if st.button("Run Knowledge Gap Analysis", type="primary"):
    if not os.environ.get("GOOGLE_API_KEY"):
        st.error("Please enter your Google Gemini API key in the sidebar.")
        st.stop()

    with st.spinner("Filtering tickets, clustering queries, auditing FAISS vector store, and drafting docs..."):
        agent = build_agent()
        result = agent.invoke({
            "raw_tickets": tickets_data,
            "handle_time_threshold": handle_threshold,
            "kb_dir": "data/existing_kb"
        })

    reports = result.get("gap_reports", [])
    status_msg = result.get("status_message", "")

    if not reports:
        st.success(f"**Safe Exit Triggered:** {status_msg}")
        st.info("No LLM tokens were wasted on article generation because zero knowledge gaps met the threshold.")
    else:
        st.success(status_msg)

        # Top Summary Metrics
        m1, m2, m3 = st.columns(3)
        m1.metric("Tickets Analyzed", len(tickets_data))
        m2.metric("Unresolved Gap Tickets", len(result.get("filtered_tickets", [])))
        m3.metric("Identified Gap Clusters", len(reports))

        st.markdown("<br>", unsafe_allow_html=True)

        # Render Each Identified Gap Cluster inside a Frosted Glass Card
        for rep in reports:
            with st.container(border=True):
                badge_color = {"ABSENT": "red", "INCOMPLETE": "orange", "MISINDEXED": "blue"}.get(rep["gap_status"], "gray")
                st.subheader(f"{rep['cluster_id']}: {rep['theme_title']}  :{badge_color}[{rep['gap_status']}]")

                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Cluster Frequency", f"{rep['ticket_count']} tickets")
                c2.metric("Avg Handle Time", f"{rep['avg_handle_time_sec']}s")
                c3.metric("FK Readability Grade", f"Grade {rep['readability']['flesch_kincaid_grade']}")
                c4.metric("Reading Ease Score", f"{rep['readability']['flesch_reading_ease']}/100")

                st.markdown(f"**Audit Finding:** {rep['reasoning']} *(Closest KB: `{rep['matched_kb_file']}`)*")
                st.markdown(f"**Recommended Action:** {rep['recommended_action']}")

                tab_doc, tab_raw, tab_faq = st.tabs([
                    "Rendered KB Draft",
                    "Raw Markdown (Copy/Download)",
                    "Interactive FAQ Widget Preview"
                ])

                with tab_doc:
                    st.markdown(rep["draft_markdown"])

                with tab_raw:
                    st.code(rep["draft_markdown"], language="markdown")
                    st.download_button(
                        label=f"Download {rep['cluster_id']}.md",
                        data=rep["draft_markdown"],
                        file_name=f"{rep['cluster_id'].lower()}_draft.md",
                        mime="text/markdown",
                        key=f"dl_{rep['cluster_id']}"
                    )

                with tab_faq:
                    st.caption("Live Preview of Automated Helpdesk FAQ Widget:")
                    for faq in rep["faq_widget_items"]:
                        with st.expander(faq["question"]):
                            st.write(faq["answer"])
                    st.caption("Widget JSON Payload:")
                    st.json(rep["faq_widget_items"])