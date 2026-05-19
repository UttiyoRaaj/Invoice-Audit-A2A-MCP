from collections import defaultdict
from typing import List
import re

from langchain_classic.schema import Document


class AugmentationAgent:
    """
    Hybrid + Diversity Re-ranking Agent
    """

    def __init__(
        self,
        max_results: int = 5,
        max_chunks_per_invoice: int = 2,
        semantic_weight: float = 0.5,
        keyword_weight: float = 0.3,
        context_weight: float = 0.2,
    ):
        self.max_results = max_results
        self.max_chunks_per_invoice = max_chunks_per_invoice
        self.semantic_weight = semantic_weight
        self.keyword_weight = keyword_weight
        self.context_weight = context_weight

    # =========================
    # Main Entry (RENAMED)
    # =========================
    def augment(self, query: str, docs: List[Document]) -> List[Document]:
        """Applies hybrid scoring + diversity-aware selection"""

        if not docs:
            return []

        query_tokens = self._tokenize(query)
        total_docs = len(docs)

        scored_docs = []

        # -------------------------
        # Phase 1: Hybrid scoring
        # -------------------------
        for rank, doc in enumerate(docs):
            semantic_score = self._semantic_rank_score(rank, total_docs)
            keyword_score = self._keyword_overlap_score(query_tokens, doc)
            context_score = self._context_type_score(doc)

            final_score = (
                self.semantic_weight * semantic_score +
                self.keyword_weight * keyword_score +
                self.context_weight * context_score
            )

            scored_docs.append((final_score, doc))

        # Sort descending
        scored_docs.sort(key=lambda x: x[0], reverse=True)

        # -------------------------
        # Phase 2: Diversity (MMR-like)
        # -------------------------
        return self._select_with_diversity(scored_docs)

    # =========================
    # Tokenization (IMPROVED)
    # =========================
    def _tokenize(self, text: str) -> set:
        words = re.findall(r"\b\w+\b", text.lower())
        return set(words)

    # =========================
    # Scoring Functions
    # =========================
    def _semantic_rank_score(self, rank: int, total_docs: int) -> float:
        return 1.0 - (rank / max(total_docs, 1))

    def _keyword_overlap_score(self, query_tokens: set, doc: Document) -> float:
        content_tokens = self._tokenize(doc.page_content)

        if not query_tokens or not content_tokens:
            return 0.0

        overlap = query_tokens.intersection(content_tokens)
        return len(overlap) / len(query_tokens)

    def _context_type_score(self, doc: Document) -> float:
        text = doc.page_content.lower()

        if any(term in text for term in ["audit", "validation", "failed", "error"]):
            return 1.0

        return 0.4

    # =========================
    # Diversity Selection
    # =========================
    def _select_with_diversity(self, scored_docs):
        results = []
        invoice_usage = defaultdict(int)

        for score, doc in scored_docs:
            invoice_id = doc.metadata.get("invoice_id", "UNKNOWN")

            if invoice_usage[invoice_id] >= self.max_chunks_per_invoice:
                continue

            results.append(doc)
            invoice_usage[invoice_id] += 1

            if len(results) >= self.max_results:
                break

        return results