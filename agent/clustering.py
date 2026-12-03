from typing import List, Dict, Any
import numpy as np
from sklearn.cluster import AgglomerativeClustering
from sentence_transformers import SentenceTransformer

def cluster_unhelpful_tickets(
    tickets: List[Dict[str, Any]],
    embedder: SentenceTransformer,
    distance_threshold: float = 0.55
) -> List[Dict[str, Any]]:
    if not tickets:
        return []

    if len(tickets) == 1:
        labels = [0]
    else:
        texts = [
            f"Query: {t['customer_query']} | Failed Searches: {', '.join(t.get('kb_search_queries', []))} | Resolution: {t['resolution_summary']}"
            for t in tickets
        ]
        embeddings = embedder.encode(texts, normalize_embeddings=True)
        clustering = AgglomerativeClustering(
            n_clusters=None,
            distance_threshold=distance_threshold,
            metric="cosine",
            linkage="average"
        )
        labels = clustering.fit_predict(embeddings)

    grouped: Dict[int, List[Dict[str, Any]]] = {}
    for ticket, label in zip(tickets, labels):
        grouped.setdefault(int(label), []).append(ticket)

    clusters = []
    for cluster_id, items in grouped.items():
        avg_handle = round(sum(t.get("handle_time_sec", 0) for t in items) / len(items), 1)
        failed_searches = list({q for t in items for q in t.get("kb_search_queries", [])})
        clusters.append({
            "cluster_id": f"GAP-{cluster_id + 1}",
            "ticket_count": len(items),
            "avg_handle_time_sec": avg_handle,
            "failed_search_queries": failed_searches,
            "tickets": items
        })

    # Sort by highest ticket frequency first
    clusters.sort(key=lambda x: x["ticket_count"], reverse=True)
    return clusters