import litellm
import json
import re


class ReflectionAgent:
    def __init__(self, model="bedrock/cohere.command-r-plus-v1:0"):
        self.model = model

    # =========================
    # Main Evaluation
    # =========================
    def evaluate(self, query, answer, docs):

        if not docs:
            return {
                "relevance": 0,
                "groundedness": 0,
                "context_usage": 0,
                "explanation": "No documents retrieved"
            }

        context = self._build_context(docs)

        from agents.prompt_templates import REFLECTION_PROMPT

        prompt = REFLECTION_PROMPT.format(question=query, context=context, answer=answer)

        response = litellm.completion(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )

        raw_output = self._safe_extract(response)

        return self._parse_json(raw_output)

    # =========================
    # Context Builder
    # =========================
    def _build_context(self, docs):
        parts = []

        for i, d in enumerate(docs, 1):
            invoice_id = d.metadata.get("invoice_id", "unknown")
            parts.append(f"[Chunk {i} | Invoice {invoice_id}]\n{d.page_content}")

        return "\n\n".join(parts)

    # =========================
    # Safe Extract
    # =========================
    def _safe_extract(self, response):
        try:
            return response.choices[0].message.content.strip()
        except Exception:
            return str(response)

    # =========================
    # Robust JSON Parser
    # =========================
    def _parse_json(self, text):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except json.JSONDecodeError:
                    pass

        return {
            "relevance": 0,
            "groundedness": 0,
            "context_usage": 0,
            "explanation": "Failed to parse LLM response",
            "raw_output": text
        }
