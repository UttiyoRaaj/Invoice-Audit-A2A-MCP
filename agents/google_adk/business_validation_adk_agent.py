from agents.google_adk.base import GoogleADKAgent
from agents.business_validation_agent import BusinessValidationAgent
from agents.invoice_validation_agent import load_rules


class GoogleADKBusinessValidationAgent(GoogleADKAgent):
    def __init__(self):
        super().__init__(
            name="BusinessValidationAgent",
            description="Google ADK agent that cross-checks invoice data against ERP records.",
            capabilities={
                "validate_business_data": "Cross-check invoice data against ERP mock system"
            },
        )
        self.rules = load_rules()

    def perform_task(self, payload: dict) -> dict:
        data = payload.get("structured_data", {})
        validator = BusinessValidationAgent(self.rules)
        report = validator.validate(data)
        return {"business_validation": report}
