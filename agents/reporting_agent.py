from datetime import datetime
import os
import json
from jinja2 import Template
from langchain_aws import ChatBedrockConverse
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser

from config.logger import get_logger

logger = get_logger("ReportingAgent")

# --------------------------
# Reporting Agent
# --------------------------
class ReportingAgent:

    def __init__(self):
        self.llm = None

    def _get_llm(self):
        if self.llm is None:
            self.llm = ChatBedrockConverse(
                model_id="cohere.command-r-plus-v1:0",
                region_name="us-east-1",
                temperature=0.1,
                max_tokens=4096
            )
        return self.llm

    def _fallback_summary(self, state):
        structured = state.get("structured_data", {})
        validation = state.get("validation_report", {})
        invoice_number = structured.get("invoice_number", "NA")
        final_decision = validation.get("final_decision", validation.get("status", "manual_review"))
        errors = validation.get("errors", [])
        warnings = validation.get("warnings", [])

        return {
            "audit_summary": (
                f"Invoice {invoice_number} processed with final decision "
                f"'{final_decision}'. Found {len(errors)} error(s) and "
                f"{len(warnings)} warning(s)."
            ),
            "recommendation": final_decision,
            "errors": errors,
            "warnings": warnings,
        }

    def run(self, state):
        invoice_number = state.get("structured_data", {}).get("invoice_number", "NA")
        logger.info("Generating audit summary for invoice: %s", invoice_number)

        # Prompt template
        from agents.prompt_templates import REPORTING_PROMPT

        try:
            prompt = PromptTemplate.from_template(REPORTING_PROMPT)
            chain = prompt | self._get_llm() | StrOutputParser()
            response = chain.invoke({
                "structured_data": json.dumps(state.get("structured_data", {}), indent=2),
                "validation_report": json.dumps(state.get("validation_report", {}), indent=2)
            })
            audit_summary = json.loads(response)
            logger.info("Audit summary generated: %s", audit_summary.get("audit_summary", "NA"))
        except Exception as e:
            logger.warning("LLM audit summary unavailable; using deterministic fallback: %s", e)
            audit_summary = self._fallback_summary(state)

        # Update state
        state["audit_summary"] = audit_summary

        return state
    
    
    def generate_html_report(self, state, OUTPUT_PATH):
        logger.info("Generating deterministic HTML report.")

        # --- extract structured data ---
        structured = state.get("structured_data", {})
        validation = state.get("validation_report", {})
        business_validation = state.get("business_validation", {})

        invoice_no = structured.get("invoice_number", "N/A")
        invoice_date = structured.get("invoice_date", "N/A")

        extended_summary = state.get("audit_summary", {})

        # --- already a dict, no need to json.loads ---
        structured_summary = extended_summary

        audit_summary = structured_summary.get(
            "audit_summary",
            f"Invoice {invoice_no} processed."
        )

        # --- correct mappings ---
        missing_fields = validation.get("errors", [])
        discrepancy_fields = business_validation.get("errors", [])
        recommendation = validation.get("final_decision", "unknown")

        # --- color mapping ---
        color_map = {
            "approved": "green",
            "rejected": "red",
            "manual_review": "yellow"
        }
        color = color_map.get(recommendation.lower(), "black")

        # --- HTML template ---
        html_template = Template("""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Invoice Report</title>
        </head>
        <body>

        <h2>Invoice Audit Report</h2>
        <p><strong>Invoice:</strong> {{ invoice_no }}</p>
        <p><strong>Date:</strong> {{ invoice_date }}</p>

        <h3>Audit Summary</h3>
        <p>{{ audit_summary }}</p>

        <h3>Missing Fields</h3>
        <ul>
        {% for f in missing_fields %}
        <li>{{ f }}</li>
        {% else %}
        <li>None</li>
        {% endfor %}
        </ul>

        <h3>Discrepancy Fields</h3>
        <ul>
        {% for f in discrepancy_fields %}
        <li>{{ f }}</li>
        {% else %}
        <li>None</li>
        {% endfor %}
        </ul>

        <h3>Recommendation</h3>
        <p style="color: {{ color }};"><strong>{{ recommendation }}</strong></p>

        </body>
        </html>
        """)

        # --- render ---
        html_content = html_template.render(
            invoice_no=invoice_no,
            invoice_date=invoice_date,
            audit_summary=audit_summary,
            missing_fields=missing_fields,
            discrepancy_fields=discrepancy_fields,
            recommendation=recommendation,
            color=color
        )

        self.create_html_file(state, html_content, OUTPUT_PATH)


    def create_html_file(self, state, output: str, OUTPUT_PATH):
        filename = os.path.basename(state.get("file_path", "unknown"))
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        file_path = os.path.join(
            OUTPUT_PATH,
            f"{filename}_{timestamp}_report.html"
        )

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(output)
