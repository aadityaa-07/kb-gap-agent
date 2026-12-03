import os
import glob
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

class KBVectorStore:
    def __init__(self, kb_dir: str, embedder: SentenceTransformer):
        self.embedder = embedder
        self.docs = []
        self.index = None
        self._load_and_index(kb_dir)

    def _load_and_index(self, kb_dir: str):
        md_files = glob.glob(os.path.join(kb_dir, "*.md"))
        for filepath in md_files:
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if content:
                    self.docs.append({
                        "filename": os.path.basename(filepath),
                        "content": content
                    })

        if not self.docs:
            return

        texts = [d["content"] for d in self.docs]
        embeddings = self.embedder.encode(texts, normalize_embeddings=True)
        dim = embeddings.shape[1]
        self.index = faiss.IndexFlatIP(dim)
        self.index.add(np.array(embeddings, dtype=np.float32))

    def search(self, query: str, top_k: int = 2):
        if not self.index or not self.docs:
            return []
        q_emb = self.embedder.encode([query], normalize_embeddings=True)
        scores, indices = self.index.search(np.array(q_emb, dtype=np.float32), min(top_k, len(self.docs)))
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx != -1:
                results.append({
                    "filename": self.docs[idx]["filename"],
                    "content": self.docs[idx]["content"],
                    "similarity_score": round(float(score), 3)
                })
        return results