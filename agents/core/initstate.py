from typing import TypedDict, List, Dict, Optional


class InvoiceState(TypedDict, total=False):
    # =========================
    # File & Metadata
    # =========================
    file_path: str
    metadata: Dict

    # =========================
    # Extraction
    # =========================
    raw_text: str
    tables: List
    structured_data: Dict

    # =========================
    # Translation
    # =========================
    translated_text: str
    original_language: str
    translation_confidence: float

    # =========================
    # Validation & Audit
    # =========================
    invoice_validation: Dict
    business_validation: Dict
    validation_report: Dict
    audit_summary: Dict

    # =========================
    # Decision Intelligence (NEW)
    # =========================
    final_decision: str        # approved / rejected / manual_review
    ai_decision: str           # raw agent decision
    confidence: float          # translation confidence

    errors: List[str]
    warnings: List[str]

    # =========================
    # System Status
    # =========================
    status: str                # started / completed / failed / indexed
    error: Optional[str]       # pipeline failure message