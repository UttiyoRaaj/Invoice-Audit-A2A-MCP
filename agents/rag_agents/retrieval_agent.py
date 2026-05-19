from pathlib import Path
from typing import List, Optional

import numpy as np
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import BedrockEmbeddings
from langchain_classic.schema import Document

VECTOR_STORE_PATH = Path("vector_store/invoices_faiss")


class RetrievalAgent:
    def __init__(self, vector_store: Optional[FAISS] = None):
        self.embeddings = BedrockEmbeddings(
            model_id="amazon.titan-embed-text-v1"
        )

        VECTOR_STORE_PATH.mkdir(parents=True, exist_ok=True)
        self.vector_store = vector_store or self._load_store()

    # =========================
    # Main Retrieval
    # =========================
    def retrieve(
        self,
        query: str,
        k: int = 5
    ) -> List[Document]:

        if not self.vector_store:
            raise ValueError(" No vector store found. Run indexing first.")

        # similarity search
        docs = self.vector_store.similarity_search(query, k=20)

        return docs

    # =========================
    # Context Builder
    # =========================
    def build_context(self, docs: List[Document]) -> str:
        context = []

        for i, doc in enumerate(docs, 1):
            context.append(f"[Chunk {i}]\n{doc.page_content}")

        return "\n\n".join(context)

    # =========================
    # Evaluation Metrics
    # =========================
    def compute_context_relevance(self, docs: List[Document], k: int = 5) -> float:
        """Simple heuristic: more retrieved docs → higher relevance"""
        if not docs:
            return 0
        return min(len(docs) / k * 10, 10)

    def compute_groundedness(self, answer: str, docs: List[Document]) -> float:
        """Fraction of answer sentences found in retrieved docs"""
        if not answer or not docs:
            return 0

        context_text = self.build_context(docs).lower()
        sentences = [s.strip() for s in answer.lower().split(".") if s.strip()]
        if not sentences:
            return 0

        grounded_count = sum(1 for s in sentences if s in context_text)
        return min(grounded_count / len(sentences) * 10, 10)  # scale 0-10

    def compute_answer_relevance(self, query: str, answer: str) -> float:
        """Semantic similarity between query and answer"""
        if not answer:
            return 0

        query_emb = self.embeddings.embed_query(query)
        answer_emb = self.embeddings.embed_query(answer)

        sim = np.dot(query_emb, answer_emb) / (np.linalg.norm(query_emb) * np.linalg.norm(answer_emb))
        return round(sim * 10, 2)  # scale 0-10

    # =========================
    # Load FAISS Store
    # =========================
    def _load_store(self) -> Optional[FAISS]:
        faiss_index_file = VECTOR_STORE_PATH / "index.faiss"

        if not VECTOR_STORE_PATH.exists() or not faiss_index_file.exists():
            print("⚠️ Vector store not found, skipping load. Index invoices first.")
            return None

        print("📂 Loading FAISS vector store...")
        return FAISS.load_local(
            VECTOR_STORE_PATH,
            self.embeddings,
            allow_dangerous_deserialization=True
        )
    
    def reload_store(self):
        """Reload latest FAISS index from disk"""
        self.vector_store = self._load_store()