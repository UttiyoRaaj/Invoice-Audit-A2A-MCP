import litellm
from collections import defaultdict
from typing import List


class GenerationAgent:
    def __init__(self, model="bedrock/cohere.command-r-plus-v1:0"):
        self.model = model

    # =========================
    # Main Generation
    # =========================
    def generate(self, query: str, docs: List) -> str:

        if not docs:
            return "No relevant documents found."

        # -------------------------
        # Group by invoice_id
        # -------------------------
        grouped = defaultdict(list)

        for doc in docs:
            invoice_id = doc.metadata.get("invoice_id", "unknown")
            grouped[invoice_id].append(doc.page_content)

        # -------------------------
        # Build context (limit chunks)
        # -------------------------
        context = ""
        max_chunks = 8  # prevent token overflow

        for inv_id, chunks in grouped.items():
            context += f"\n===== INVOICE {inv_id} =====\n"

            for chunk in chunks[:max_chunks]:
                context += chunk + "\n"

        from agents.prompt_templates import RAG_GENERATION_PROMPT

        prompt = RAG_GENERATION_PROMPT.format(context=context, question=query)

        # -------------------------
        # Call LiteLLM
        # -------------------------
        response = litellm.completion(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1
        )

        # -------------------------
        # Safe response handling
        # -------------------------
        try:
            return response.choices[0].message.content.strip()
        except Exception:
            return str(response)