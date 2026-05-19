import logging
import re
from typing import List, Tuple

logger = logging.getLogger("RAIGuardrails")

SENSITIVE_PATTERNS = [
    r"\bssn\b",
    r"\bcredit card\b",
    r"\baccount number\b",
    r"\bbank account\b",
    r"\bpassword\b",
]


class GuardrailResult:
    def __init__(self, valid: bool, issues: List[str] = None):
        self.valid = valid
        self.issues = issues or []

    def add_issue(self, issue: str):
        self.issues.append(issue)
        self.valid = False


class RAIGuardrail:
    def validate_prompt(self, prompt: str) -> GuardrailResult:
        issues = []
        if len(prompt) > 12000:
            issues.append("Prompt exceeds safe length and may be truncated.")

        if any(re.search(pattern, prompt, re.IGNORECASE) for pattern in SENSITIVE_PATTERNS):
            issues.append("Prompt contains sensitive content or PII.")

        return GuardrailResult(valid=not issues, issues=issues)

    def validate_output(self, output: str) -> GuardrailResult:
        issues = []
        if any(re.search(pattern, output, re.IGNORECASE) for pattern in SENSITIVE_PATTERNS):
            issues.append("Output contains sensitive content or PII.")

        if len(output.split()) > 2500:
            issues.append("Output is unusually long and may be verbose.")

        return GuardrailResult(valid=not issues, issues=issues)

    def check_data_privacy(self, text: str) -> GuardrailResult:
        issues = []
        if any(re.search(pattern, text, re.IGNORECASE) for pattern in SENSITIVE_PATTERNS):
            issues.append("Detected potential PII in text.")
        return GuardrailResult(valid=not issues, issues=issues)

    def enforce(self, prompt: str, output: str) -> Tuple[GuardrailResult, GuardrailResult]:
        prompt_result = self.validate_prompt(prompt)
        output_result = self.validate_output(output)
        if not prompt_result.valid:
            logger.warning("RAI guardrail prompt issues: %s", prompt_result.issues)
        if not output_result.valid:
            logger.warning("RAI guardrail output issues: %s", output_result.issues)
        return prompt_result, output_result
