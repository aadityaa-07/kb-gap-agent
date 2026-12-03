from typing import TypedDict, List, Dict, Any, Literal
from pydantic import BaseModel, Field
import textstat
from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI
from sentence_transformers import SentenceTransformer

from agent.vector_store import KBVectorStore
from agent.clustering import cluster_unhelpful_tickets

# --- Structured Output Schemas ---
class FAQItem(BaseModel):
    question: str = Field(description="Clear consumer-facing question")
    answer: str = Field(description="Concise, actionable answer under 50 words")

class GapAnalysisOutput(BaseModel):
    theme_title: str = Field(description="Short descriptive name of the customer issue cluster")
    gap_status: Literal["ABSENT", "INCOMPLETE", "MISINDEXED"] = Field(
        description="ABSENT if topic is missing from KB; INCOMPLETE if KB has outdated/partial info; MISINDEXED if exact answer exists in KB under an unrelated article/title"
    )
    reasoning: str = Field(description="1-2 sentence explanation referencing existing KB files and agent notes")
    matched_kb_file: str = Field(description="Filename of closest existing KB article, or 'None'")
    recommended_action: str = Field(description="Specific action for KB manager (e.g., Create new article, Add addendum, Update tags/title)")
    draft_markdown: str = Field(description="Ready-to-publish Markdown article, addendum, or re-indexing guide in simple English for Indian consumers")
    faq_widget_items: List[FAQItem] = Field(description="3 automated Q&A pairs for an interactive helpdesk widget")

# --- LangGraph State ---
class AgentState(TypedDict):
    raw_tickets: List[Dict[str, Any]]
    handle_time_threshold: int
    kb_dir: str
    filtered_tickets: List[Dict[str, Any]]
    clusters: List[Dict[str, Any]]
    gap_reports: List[Dict[str, Any]]
    status_message: str

# Shared embedder instance
_EMBEDDER = SentenceTransformer("all-MiniLM-L6-v2")

def filter_tickets_node(state: AgentState) -> Dict[str, Any]:
    raw = state.get("raw_tickets", [])
    threshold = state.get("handle_time_threshold", 600)

    filtered = [
        t for t in raw
        if isinstance(t, dict)
        and "customer_query" in t
        and (t.get("kb_helpful") is False or t.get("handle_time_sec", 0) > threshold)
    ]

    if not filtered:
        return {
            "filtered_tickets": [],
            "clusters": [],
            "gap_reports": [],
            "status_message": "SAFE_EXIT: No qualifying knowledge gap tickets found (all tickets had helpful KB ratings and normal handle times, or input was empty)."
        }

    return {
        "filtered_tickets": filtered,
        "status_message": f"Filtered {len(filtered)} gap tickets from {len(raw)} total tickets."
    }

def route_after_filter(state: AgentState) -> str:
    if not state.get("filtered_tickets"):
        return "end"
    return "cluster"

def cluster_queries_node(state: AgentState) -> Dict[str, Any]:
    clusters = cluster_unhelpful_tickets(state["filtered_tickets"], _EMBEDDER)
    return {"clusters": clusters}

def analyze_and_draft_node(state: AgentState) -> Dict[str, Any]:
    llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite", temperature=0.2)
    structured_llm = llm.with_structured_output(GapAnalysisOutput)
    kb_store = KBVectorStore(state["kb_dir"], _EMBEDDER)

    reports = []
    for cluster in state["clusters"]:
        sample_queries = " | ".join(t["customer_query"] for t in cluster["tickets"])
        kb_matches = kb_store.search(sample_queries, top_k=2)

        kb_context = "\n\n".join(
            f"--- File: {m['filename']} (Similarity: {m['similarity_score']}) ---\n{m['content']}"
            for m in kb_matches
        ) or "No existing KB documents found."

        ticket_evidence = "\n".join(
            f"- Query: {t['customer_query']}\n  Agent Notes: {t['agent_notes']}\n  Resolution: {t['resolution_summary']}"
            for t in cluster["tickets"]
        )

        prompt = f"""You are a Senior Knowledge Base Manager and Technical Writer for an Indian consumer fintech app.
Analyze this cluster of unresolved/high-handle-time support tickets and compare against existing KB articles.

CLUSTER METRICS:
- Ticket Count: {cluster['ticket_count']}
- Avg Handle Time: {cluster['avg_handle_time_sec']} seconds
- Failed Agent KB Searches: {', '.join(cluster['failed_search_queries'])}

TICKET EVIDENCE & VERIFIED AGENT RESOLUTIONS:
{ticket_evidence}

RETRIEVED EXISTING KB ARTICLES:
{kb_context}

INSTRUCTIONS:
1. Classify the gap accurately as ABSENT, INCOMPLETE, or MISINDEXED.
2. Write a clear, ready-to-publish Markdown article (or addendum if INCOMPLETE, or SEO/cross-link patch if MISINDEXED) synthesizing the verified resolutions from agent notes.
3. Write in plain, simple English (Grade 6-8 reading level) suitable for Indian consumers. Use short sentences, bullet points, and bold UI paths.
4. Generate 3 concise Q&A pairs for an interactive helpdesk widget."""

        result: GapAnalysisOutput = structured_llm.invoke(prompt)

        # Extra Credit: Readability Scoring & Auto-Simplification Loop
        fk_grade = round(textstat.flesch_kincaid_grade(result.draft_markdown), 1)
        reading_ease = round(textstat.flesch_reading_ease(result.draft_markdown), 1)
        draft_md = result.draft_markdown

        if fk_grade > 9.0:
           simplify_prompt = f"""Rewrite the following Markdown help article so it scores between Grade 6 and 8 on the Flesch-Kincaid readability scale for Indian consumers. Use shorter sentences (under 15 words) and simple everyday words while keeping all technical steps intact:\n\n{draft_md}"""
           resp_content = llm.invoke(simplify_prompt).content
           if isinstance(resp_content, list):
             draft_md = "".join(
                 block.get("text", "") if isinstance(block, dict) else str(block)
                 for block in resp_content
             )
           else:
             draft_md = str(resp_content)
           fk_grade = round(textstat.flesch_kincaid_grade(draft_md), 1)
           reading_ease = round(textstat.flesch_reading_ease(draft_md), 1)

        reports.append({
            "cluster_id": cluster["cluster_id"],
            "ticket_count": cluster["ticket_count"],
            "avg_handle_time_sec": cluster["avg_handle_time_sec"],
            "failed_search_queries": cluster["failed_search_queries"],
            "theme_title": result.theme_title,
            "gap_status": result.gap_status,
            "reasoning": result.reasoning,
            "matched_kb_file": result.matched_kb_file,
            "recommended_action": result.recommended_action,
            "draft_markdown": draft_md,
            "faq_widget_items": [item.model_dump() for item in result.faq_widget_items],
            "readability": {
                "flesch_kincaid_grade": fk_grade,
                "flesch_reading_ease": reading_ease,
                "audience_fit": "Optimal (Grade 6-8)" if fk_grade <= 8.5 else "Acceptable"
            }
        })

    return {
        "gap_reports": reports,
        "status_message": f"Successfully identified {len(reports)} knowledge base gap clusters."
    }

def build_agent():
    workflow = StateGraph(AgentState)
    workflow.add_node("filter_tickets", filter_tickets_node)
    workflow.add_node("cluster_queries", cluster_queries_node)
    workflow.add_node("analyze_and_draft", analyze_and_draft_node)

    workflow.set_entry_point("filter_tickets")
    workflow.add_conditional_edges(
        "filter_tickets",
        route_after_filter,
        {"cluster": "cluster_queries", "end": END}
    )
    workflow.add_edge("cluster_queries", "analyze_and_draft")
    workflow.add_edge("analyze_and_draft", END)

    return workflow.compile()