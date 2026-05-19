import os
import requests
from config.logger import get_logger
from dotenv import load_dotenv

load_dotenv()

logger = get_logger("BusinessValidation")


class BusinessValidationAgent:

    def __init__(self, rules, erp_base_url=os.getenv("ERP_BASE_URL")):
        self.rules = rules
        self.erp_base_url = erp_base_url

        self.tolerances = rules.get("tolerances", {})
        logger.info(f"BusinessValidationAgent initialized | base_url={erp_base_url}")

    # =========================
    # STATUS PRIORITY
    # =========================
    def update_status(self, report, new_status):
        priority = {
            "approved": 0,
            "flagged": 1,
            "manual_review": 2,
            "rejected": 3
        }

        if priority[new_status] > priority[report["status"]]:
            report["status"] = new_status

    # =========================
    # MAIN VALIDATION
    # =========================
    def validate(self, data):

        logger.info("Validation started")

        report = {
            "errors": [],
            "warnings": [],
            "status": "approved"
        }

        po_number = data.get("po_number")
        vendor_name = data.get("vendor_name")

        if not po_number:
            report["errors"].append("Missing PO number")
            self.update_status(report, "flagged")
            # return report

        try:
            # API Calls
            po_resp = requests.get(f"{self.erp_base_url}/po/{po_number}")
            vendor_resp = requests.get(f"{self.erp_base_url}/vendor_name/{vendor_name}")

            if po_resp.status_code != 200:
                report["errors"].append("PO not found in ERP")
                self.update_status(report, "flagged")
                # return report

            if vendor_resp.status_code != 200:
                report["errors"].append("Vendor not found in ERP")
                self.update_status(report, "flagged")
                # return report

            po_data = po_resp.json()
            vendor_data = vendor_resp.json()

            # Validations
            self.compare_items(data, po_data, report)
            self.compare_tax(data, po_data, report)
            self.compare_currency(data, po_data, vendor_data, report)
            self.compare_vendor(data, vendor_data, report)

        except Exception as e:
            logger.error(f"Validation exception: {e}")
            report["warnings"].append(str(e))
            self.update_status(report, "manual_review")

        logger.info(f"Validation completed | status={report['status']}")
        return report

    # =========================
    # ITEM VALIDATION
    # =========================
    def compare_items(self, data, po_data, report):

        po_items = {
            i.get("item_code"): i
            for i in po_data.get("line_items", [])
            if i.get("item_code")
        }

        qty_tol = self.tolerances.get("quantity_difference_percent", 0)
        price_tol = self.tolerances.get("price_difference_percent", 5)

        for idx, item in enumerate(data.get("line_items", [])):

            code = item.get("item_code")

            if code not in po_items:
                report["errors"].append(f"Line {idx+1}: Item not in PO")
                self.update_status(report, "flagged")
                continue

            po_item = po_items[code]

            # Quantity check
            inv_qty = item.get("quantity", 0)
            po_qty = po_item.get("quantity", 0)

            if po_qty == 0:
                continue

            diff_qty = abs(inv_qty - po_qty)
            pct_qty = (diff_qty / po_qty) * 100

            if pct_qty > qty_tol:
                report["errors"].append(f"Line {idx+1}: Quantity mismatch")
                self.update_status(report, "rejected")

            # Price check
            inv_price = item.get("unit_price", 0)
            po_price = po_item.get("unit_price", 0)

            if po_price == 0:
                continue

            diff_price = abs(inv_price - po_price)
            pct_price = (diff_price / po_price) * 100

            if pct_price > price_tol:
                report["errors"].append(f"Line {idx+1}: Price exceeds tolerance")
                self.update_status(report, "manual_review")

    # =========================
    # TAX VALIDATION
    # =========================
    def compare_tax(self, data, po_data, report):

        tax_tol = self.tolerances.get("tax_difference_percent", 2)

        inv_tax = data.get("tax_amount", 0)
        po_tax = po_data.get("tax_amount", 0)

        if po_tax == 0:
            return

        diff = abs(inv_tax - po_tax)
        pct = (diff / po_tax) * 100

        if pct > tax_tol:
            report["warnings"].append("Tax mismatch with PO")
            self.update_status(report, "manual_review")

    # =========================
    # CURRENCY VALIDATION
    # =========================
    def compare_currency(self, data, po_data, vendor_data, report):

        inv_currency = (data.get("currency") or "").strip().upper()
        po_currencies = {
            (i.get("currency") or "").strip().upper()
            for i in po_data.get("line_items", [])
            if i.get("currency")
        }

        po_currency = next(iter(po_currencies))
        vendor_currency = (vendor_data.get("currency") or "").strip().upper()

        if inv_currency != po_currency:
            report["errors"].append("Currency mismatch with PO")
            self.update_status(report, "rejected")

        if inv_currency != vendor_currency:
            report["errors"].append("Currency mismatch with vendor")
            self.update_status(report, "rejected")

    # =========================
    # VENDOR VALIDATION
    # =========================
    def compare_vendor(self, data, vendor_data, report):

        inv_vendor = (data.get("vendor_name") or "").strip().lower()
        erp_vendor = (vendor_data.get("vendor_name") or "").strip().lower()

        if inv_vendor != erp_vendor:
            report["warnings"].append("Vendor name mismatch")
            self.update_status(report, "manual_review")