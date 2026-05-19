from fastapi import FastAPI, HTTPException
import json
from pathlib import Path

app = FastAPI(title="Mock ERP API")

# =========================
# LOAD JSON DATA
# =========================
BASE_DIR = Path(__file__).resolve().parent

def load_json(file_name):
    with open(BASE_DIR / file_name, "r") as f:
        return json.load(f)

PO_DATA = load_json("data/PO_Records.json")
ITEM_DATA = load_json("data/sku_master.json")
VENDOR_DATA = load_json("data/vendors.json")

# =========================
# CREATE LOOKUPS (FAST ACCESS)
# =========================
PO_DB = {po["po_number"]: po for po in PO_DATA}
ITEM_DB = {item["item_code"]: item for item in ITEM_DATA}
VENDOR_DB = {vendor["vendor_id"]: vendor for vendor in VENDOR_DATA}
VENDOR_NAME_DB = {vendor["vendor_name"].strip().lower(): vendor for vendor in VENDOR_DATA}

# =========================
# HEALTH CHECK
# =========================
@app.get("/")
def root():
    return {"message": "Mock ERP API is running with JSON DB"}

# =========================
# GET PO
# =========================
@app.get("/po/{po_number}")
def get_po(po_number: str):
    po = PO_DB.get(po_number)

    if not po:
        raise HTTPException(status_code=404, detail="PO not found")

    # 🔥 Enrich line items with item master data
    enriched_items = []
    for item in po.get("line_items", []):
        item_code = item.get("item_code")
        item_master = ITEM_DB.get(item_code)
        if not item_master:
            raise HTTPException(status_code=400, detail=f"Invalid item_code: {item_code}")

        enriched_item = {
            **item,
            "category": item_master.get("category"),
            "uom": item_master.get("uom"),
            "gst_rate": item_master.get("gst_rate")
        }

        enriched_items.append(enriched_item)

    # Map vendor_id to vendor_name
    vendor = VENDOR_DB.get(po["vendor_id"], {})

    # Optional: calculate total amount
    total_amount = sum(item["qty"] * item["unit_price"] for item in po["line_items"])

    return {
        "po_number": po["po_number"],
        "vendor_id": po["vendor_id"],
        "vendor_name": vendor.get("vendor_name"),
        "line_items": enriched_items,
        "total_amount": total_amount
    }

# =========================
# GET VENDOR
# =========================
@app.get("/vendor_id/{vendor_id}")
def get_vendor(vendor_id: str):
    vendor = VENDOR_DB.get(vendor_id)

    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    return vendor

@app.get("/vendor_name/{vendor_name}")
def get_vendor_by_name(vendor_name: str):
    vendor = VENDOR_NAME_DB.get(vendor_name.strip().lower()) if vendor_name else None

    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    return vendor

# =========================
# OPTIONAL: LIST ALL
# =========================
@app.get("/po")
def list_pos():
    return list(PO_DB.values())

@app.get("/vendor")
def list_vendors():
    return list(VENDOR_DB.values())

@app.get("/items")
def list_items():
    return list(ITEM_DB.values())
