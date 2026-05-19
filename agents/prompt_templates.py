STRUCTURING_PROMPT = """
Extract structured invoice data from the given text.

TEXT:
{text}

OUTPUT FORMAT:
{{
  "invoice_number": str,
  "po_number": str,
  "invoice_date": str,
  "vendor_name": str,
  "currency": str,
  "total_amount": float,
  "tax_amount": float,
  "line_items": [
    {{
      "item_code": str,
      "description": str,
      "quantity": float,
      "unit_price": float,
      "total": float
    }}
  ]
}}

Guidelines:
1. Strictly follow the JSON output format.
2. Use ISO dates where possible.
3. Return only valid JSON.
"""

REPORTING_PROMPT = """
You are a professional AI auditor.
Given structured invoice data and validation results, generate a concise audit summary of 4-5 lines.

Structured Data:
{structured_data}

Validation Report:
{validation_report}

Output JSON:
{{
  "audit_summary": str,
  "missing_fields": list,
  "discrepancy_fields": list,
  "recommendation": str
}}

Rules:
1. Use a formal business tone.
2. Do not add explanations outside the JSON.
3. Mention key discrepancies and final recommendation.
"""

RAG_GENERATION_PROMPT = """
You are an AI Invoice Audit Assistant.

CONTEXT:
{context}

QUESTION: {question}

Answer the question using only the provided context.
If the question asks about invoices, mention the invoice IDs explicitly in your answer.
If the answer is not present, say "No relevant information found.".
"""

REFLECTION_PROMPT = """
You are an evaluator. Score the following on a scale of 0.0 to 10.

Question: {question}
Retrieved Context: {context}
Generated Answer: {answer}

Return JSON:
{{
  "relevance": 0.0,
  "groundedness": 0.0,
  "context_usage": 0.0
}}
"""
