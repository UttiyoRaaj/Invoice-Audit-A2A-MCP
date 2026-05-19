import yaml
import re
from datetime import datetime
from dateutil import parser

from config.logger import get_logger

logger = get_logger("InvoiceValidation")


def load_rules(path="config/rules.yaml"):
    logger.info(f"Loading rules from {path}")
    with open(path, "r") as f:
        return yaml.safe_load(f)


class InvoiceValidationAgent:

    def __init__(self, rules):
        self.rules = rules
        logger.info("InvoiceValidationAgent initialized")

    # =========================
    # MAIN VALIDATION
    # =========================
    def validate(self, data):

        logger.info("Validation started")

        report = {
            "status": "approved",
            "errors": [],
            "warnings": []
        }

        self.normalize(data, report)

        self.check_required_fields(data, report)
        self.check_data_types(data, report)
        self.check_totals(data, report)
        self.check_tax(data, report)
        self.check_inconsistencies(data, report)

        self.finalize_status(report)

        logger.info(f"Validation completed | status={report['status']}")
        return report

    # =========================
    # STATUS HANDLING
    # =========================
    def finalize_status(self, report):
        if report["errors"]:
            report["status"] = "rejected"
        elif report["warnings"]:
            report["status"] = "flagged"
        else:
            report["status"] = "approved"

    # =========================
    # NORMALIZATION
    # =========================
    def normalize(self, data, report):

        logger.info("Normalization started")

        symbol_map = self.rules.get("currency_symbol_map", {})
        currency_list = self.rules.get("accepted_currencies", [])

        currency = data.get("currency")

        if currency in symbol_map:
            currency = symbol_map[currency]

        if currency:
            currency = currency.strip().upper()

        # fallback detection
        if not currency:
            raw = str(data)
            for symbol, iso in symbol_map.items():
                if symbol in raw:
                    currency = iso
                    break

        # validate currency
        if currency not in currency_list:
            report["errors"].append(f"Currency '{currency}' not accepted")
            if self.rules["validation_policies"]["invalid_currency_action"] == "reject":
                report["status"] = "rejected"

        data["currency"] = currency

        # normalize amounts
        data["total_amount"] = self.parse_amount(data.get("total_amount"))
        data["tax_amount"] = self.parse_amount(data.get("tax_amount"))
        data["invoice_date"] = self.parse_date(data.get("invoice_date"))

        # normalize line items
        seen = set()
        cleaned_items = []

        for item in data.get("line_items", []):

            if "code" in item:
                item["item_code"] = item.pop("code")
            if "price" in item:
                item["unit_price"] = item.pop("price")

            item["quantity"] = self.parse_amount(item.get("quantity"))
            item["unit_price"] = self.parse_amount(item.get("unit_price"))
            item["total"] = self.parse_amount(item.get("total"))

            key = (item.get("item_code"), item.get("total"))
            if key not in seen:
                seen.add(key)
                cleaned_items.append(item)

        data["line_items"] = cleaned_items

        logger.info(f"Normalization completed | items={len(cleaned_items)}")

    # =========================
    # HELPERS
    # =========================
    def parse_amount(self, value):
        if value is None:
            return 0.0
        value = str(value)
        cleaned = re.sub(r"[^\d.]", "", value)
        try:
            return float(cleaned) if cleaned else 0.0
        except ValueError:
            return 0.0

    def parse_date(self, value):
        if not value:
            return None

        formats = [
            "%Y-%m-%d",
            "%d/%m/%Y",
            "%d.%m.%Y",
            "%B %d, %Y",
            "%d %B %Y"
        ]

        for fmt in formats:
            try:
                return datetime.strptime(value, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue

        try:
            return parser.parse(str(value), dayfirst=True).strftime("%Y-%m-%d")
        except (ValueError, TypeError, OverflowError):
            return value

    # =========================
    # VALIDATIONS
    # =========================
    def check_required_fields(self, data, report):

        for field in self.rules["required_fields"]["header"]:
            if not data.get(field):
                report["errors"].append(f"Missing header field: {field}")

        for i, item in enumerate(data.get("line_items", [])):
            for field in self.rules["required_fields"]["line_item"]:
                if not item.get(field):
                    report["errors"].append(
                        f"Line {i+1}: Missing field {field}"
                    )

    def check_data_types(self, data, report):

        for field, dtype in self.rules["data_types"].items():
            value = self._get_value(data, field)

            if value is None:
                continue

            try:
                if dtype == "float":
                    float(value)
                elif dtype == "date":
                    parser.parse(str(value))
                elif dtype == "str":
                    str(value)
            except (ValueError, TypeError, OverflowError):
                report["warnings"].append(
                    f"Invalid type for {field}: {value}"
                )

    def check_totals(self, data, report):

        subtotal = sum(i.get("total", 0) for i in data.get("line_items", []))
        tax = data.get("tax_amount", 0)
        total = data.get("total_amount")

        calculated = subtotal + tax

        if total:
            diff = abs(calculated - total)
            pct = (diff / total) * 100 if total else 0

            tolerance = self.rules["tolerances"].get("price_difference_percent", 5)

            if pct > tolerance:
                report["warnings"].append(
                    f"Total mismatch: expected {calculated}, found {total}"
                )

    def check_tax(self, data, report):

        tax_rules = self.rules.get("tax", {})
        if not tax_rules.get("enabled", False):
            return

        subtotal = sum(i.get("total", 0) for i in data.get("line_items", []))
        expected = subtotal * tax_rules.get("default_rate", 0.1)
        actual = data.get("tax_amount")

        if actual:
            diff = abs(expected - actual)
            pct = (diff / actual) * 100 if actual else 0

            tolerance = self.rules["tolerances"].get("tax_difference_percent", 2)

            if pct > tolerance:
                report["warnings"].append(
                    f"Tax mismatch: expected {expected}, found {actual}"
                )

    def check_inconsistencies(self, data, report):

        for i, item in enumerate(data.get("line_items", [])):

            if item.get("quantity", 0) <= 0:
                report["warnings"].append(
                    f"Line {i+1}: Invalid quantity"
                )

            if item.get("unit_price", 0) <= 0:
                report["warnings"].append(
                    f"Line {i+1}: Invalid unit price"
                )

    def _get_value(self, data, key):
        if key in data:
            return data[key]
        for item in data.get("line_items", []):
            if key in item:
                return item[key]
        return None
