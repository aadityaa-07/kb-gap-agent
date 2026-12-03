# Self-Healing Knowledge Base Agent

An autonomous AI agent built with **LangGraph**, **Sentence-Transformers**, **FAISS**, **Scikit-Learn**, and **Google Gemini** that detects knowledge base gaps from daily support tickets, audits existing documentation, and drafts ready-to-publish Markdown articles and interactive FAQ widget payloads.

## Features

- **SLA & Feedback Filtering:** Isolates resolved tickets marked `kb_helpful: false` or exceeding the handle-time threshold (`>600s`).
- **Semantic Clustering:** Uses `all-MiniLM-L6-v2` embeddings and cosine-distance `AgglomerativeClustering` to group recurring unaddressed issues without hardcoding cluster counts.
- **FAISS KB Audit:** Searches existing Markdown docs to classify each gap as **ABSENT**, **INCOMPLETE**, or **MISINDEXED**.
- **Automated Drafting & FAQ Widget Output:** Generates ready-to-publish Markdown articles/addendums plus JSON Q&A pairs for helpdesk widgets.
- **Readability Optimization (Extra Credit):** Scores drafts using `textstat` (Flesch-Kincaid Grade Level) and automatically simplifies sentences if the grade exceeds `9.0` to ensure clarity for Indian consumer audiences.
- **Safe-Failure Guardrail:** Gracefully exits early (`SAFE_EXIT`) when zero tickets meet the gap criteria or input batches are empty/healthy, preventing empty-array clustering errors and unnecessary LLM calls.

## Architecture

1. **Filter Node (`filter_tickets_node`):** Filters daily resolved tickets by negative KB feedback or SLA handle-time breach. Routes empty/healthy batches directly to `SAFE_EXIT`.
2. **Semantic Clustering Node (`cluster_tickets_node`):** Embeds ticket queries, failed search queries, and agent resolution notes into normalized vectors and clusters recurring themes dynamically.
3. **Audit & Drafting Node (`audit_and_draft_node`):** Queries the FAISS index of existing docs, classifies gap status via structured Gemini outputs, drafts Markdown documentation + FAQ Q&A pairs, and runs the Flesch-Kincaid readability simplification check.

## How to Run Locally

1. **Clone the repository and navigate into the folder:**
   ```bash
   git clone https://github.com/aadityaa-07/kb-gap-agent.git
   cd kb-gap-agent
'''

2. **Create and activate a virtual environment:** `python3 -m venv venv && source venv/bin/activate`
3. **Install dependencies:** `pip install -r requirements.txt`
4. **Set your Gemini API key:** `export GOOGLE_API_KEY="your_gemini_api_key_here"`
5. **Launch the app:** `streamlit run app.py`