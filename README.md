# Self-Healing Knowledge Base Agent

An autonomous AI agent built with **LangGraph**, **Sentence-Transformers**, **FAISS**, **Scikit-Learn**, and **Google Gemini** that detects knowledge base gaps from daily support tickets, audits existing documentation, and drafts ready-to-publish Markdown articles and interactive FAQ widget payloads.

## Features
- **SLA & Feedback Filtering:** Isolates resolved tickets marked `kb_helpful: false` or exceeding the handle-time threshold (`>600s`).
- **Semantic Clustering:** Uses `all-MiniLM-L6-v2` embeddings and cosine-distance `AgglomerativeClustering` to group recurring unaddressed issues without hardcoding cluster counts.
- **FAISS KB Audit:** Searches existing Markdown docs to classify each gap as **ABSENT**, **INCOMPLETE**, or **MISINDEXED**.
- **Automated Drafting & FAQ Widget Output:** Generates ready-to-publish Markdown articles/addendums plus JSON Q&A pairs for helpdesk widgets.
- **Readability Optimization (Extra Credit):** Scores drafts using `textstat` (Flesch-Kincaid Grade Level) and automatically simplifies sentences if the grade exceeds 9.0 to ensure clarity for Indian consumer audiences.
- **Safe-Failure Guardrail:** Gracefully exits early (`SAFE_EXIT`) when zero tickets meet the gap criteria or input batches are empty/healthy, preventing empty-array clustering errors and unnecessary LLM calls.

## How to Run Locally
1. Clone the repository and navigate into the folder:
   ```bash
   git clone <your-repo-url>
   cd KB-AGENT-GAP