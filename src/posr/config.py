"""Paths, file names and the few business rules the analysis depends on."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
RAW_FILE = RAW / "SCMS_Delivery_History_Dataset_20150929.csv"
MANIFEST = ROOT / "data" / "MANIFEST.json"
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
SQL_DIR = ROOT / "sql"
RESULTS = ROOT / "results"
CHARTS = RESULTS / "charts"

# Column names in the source file, mapped to short snake_case names.
COLUMNS = {
    "ID": "line_id",
    "Project Code": "project_code",
    "PQ #": "pq_no",
    "PO / SO #": "po_no",
    "ASN/DN #": "shipment_no",
    "Country": "country",
    "Managed By": "managed_by",
    "Fulfill Via": "fulfill_via",
    "Vendor INCO Term": "inco_term",
    "Shipment Mode": "shipment_mode",
    "PQ First Sent to Client Date": "pq_sent_raw",
    "PO Sent to Vendor Date": "po_sent_raw",
    "Scheduled Delivery Date": "scheduled_raw",
    "Delivered to Client Date": "delivered_raw",
    "Delivery Recorded Date": "recorded_raw",
    "Product Group": "product_group",
    "Sub Classification": "sub_class",
    "Vendor": "vendor",
    "Item Description": "item",
    "Molecule/Test Type": "molecule",
    "Brand": "brand",
    "Dosage": "dosage",
    "Dosage Form": "dosage_form",
    "Unit of Measure (Per Pack)": "units_per_pack",
    "Line Item Quantity": "qty",
    "Line Item Value": "line_value",
    "Pack Price": "pack_price",
    "Unit Price": "unit_price",
    "Manufacturing Site": "mfg_site",
    "First Line Designation": "first_line",
    "Weight (Kilograms)": "weight_raw",
    "Freight Cost (USD)": "freight_raw",
    "Line Item Insurance (USD)": "insurance_usd",
}

# Text placeholders found in date, weight and freight fields, and the status code each one becomes.
DATE_PLACEHOLDERS = {
    "Pre-PQ Process": "PRE_PQ",
    "Date Not Captured": "NOT_CAPTURED",
    "N/A - From RDC": "FROM_RDC",
}
WEIGHT_PLACEHOLDERS = {"Weight Captured Separately": "CAPTURED_SEPARATELY"}
FREIGHT_PLACEHOLDERS = {
    "Freight Included in Commodity Cost": "IN_COMMODITY_COST",
    "Invoiced Separately": "INVOICED_SEPARATELY",
}

# Business rules.
RECORD_LAG_DAYS = 30        # a delivery recorded more than 30 days after it happened counts as a late record update
MIN_VENDOR_LINES = 30       # vendors need at least 30 direct-drop lines to get an on-time rate on the scorecard
NAME_MATCH_SCORE = 88       # rapidfuzz token-sort score for flagging two vendor names as a possible duplicate
PRICE_OUTLIER_X = 10       # a pack price 10x above or below the item's median that year is treated as an entry error
PRICE_MIN_VENDORS = 2       # an item needs at least two vendors in the same year for the price comparison

DIRECT = "Direct Drop"      # bought straight from a vendor: these lines are purchase orders
RDC = "From RDC"            # shipped from a regional distribution centre: internal stock moves, no vendor PO
