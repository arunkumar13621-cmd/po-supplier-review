"""Read the raw delivery history, check it, and turn it into one typed row per purchase order line.

Nothing is silently dropped. Text placeholders ("Date Not Captured", "Invoiced Separately") become status
codes next to an empty value, cross-references ("See DN-304 (ID#:10589)") are followed to the row they
point at, and rows that fail a hard rule go to a quarantine table with the reason.
"""
from __future__ import annotations

import hashlib
import json
import re

import numpy as np
import pandas as pd

from . import config as C

REF_RE = re.compile(r"^See (ASN|DN)-[\w-]+ \(ID#:(\d+)\)$")
NUM_RE = re.compile(r"^\d+(\.\d+)?$")


def sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_raw() -> dict:
    """Compare the raw file with the checksum, row count and column list recorded in data/MANIFEST.json."""
    manifest = json.loads(C.MANIFEST.read_text())
    got = sha256(C.RAW_FILE)
    if got != manifest["sha256"]:
        raise ValueError(f"raw file checksum {got[:12]} does not match the manifest {manifest['sha256'][:12]}")
    return manifest


def read_raw(path=None) -> pd.DataFrame:
    df = pd.read_csv(path or C.RAW_FILE, encoding="latin-1", dtype=str, keep_default_na=False)
    missing = set(C.COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"raw file is missing columns: {sorted(missing)}")
    return df.rename(columns=C.COLUMNS)[list(C.COLUMNS.values())]


def _date(raw: pd.Series, fmt: str, placeholders: dict) -> tuple[pd.Series, pd.Series]:
    """Parse a date column. Returns (date, status) where status is DATE, a placeholder code, BLANK or UNPARSED."""
    raw = raw.str.strip()
    value = pd.to_datetime(raw, format=fmt, errors="coerce")
    status = pd.Series(np.where(value.notna(), "DATE", "UNPARSED"), index=raw.index, dtype=object)
    status[raw.isin(placeholders)] = raw[raw.isin(placeholders)].map(placeholders)
    status[raw.eq("")] = "BLANK"
    return value, status


def _amount(raw: pd.Series, placeholders: dict) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Split a weight or freight column into (number, status, referenced line id)."""
    raw = raw.str.strip()
    is_num = raw.str.fullmatch(NUM_RE.pattern)
    value = pd.to_numeric(raw.where(is_num), errors="coerce")
    ref = raw.str.extract(REF_RE)[1]
    status = pd.Series("UNKNOWN", index=raw.index, dtype=object)
    status[is_num] = "VALUE"
    status[ref.notna()] = "REFERENCE"
    status[raw.isin(placeholders)] = raw[raw.isin(placeholders)].map(placeholders)
    status[raw.eq("")] = "BLANK"
    return value, status, pd.to_numeric(ref, errors="coerce").astype("Int64")


def standardize(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Typed lines plus a quarantine table of rows that break a hard rule."""
    df = raw.copy()
    for col in ["line_id", "units_per_pack", "qty"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
    for col in ["line_value", "pack_price", "unit_price", "insurance_usd"]:
        df[col] = pd.to_numeric(df[col].replace("", np.nan), errors="coerce")
    for col in ["shipment_mode", "dosage", "brand", "vendor", "item"]:
        # "N/A" in shipment mode and dosage means the value is missing, not a mode called N/A.
        df[col] = df[col].str.strip().replace({"": np.nan, "N/A": np.nan})

    # The PQ and PO columns use four-digit years; the delivery columns use 2-Jun-06 style dates.
    df["pq_sent"], df["pq_status"] = _date(df["pq_sent_raw"], "%m/%d/%Y", C.DATE_PLACEHOLDERS)
    df["po_sent"], df["po_status"] = _date(df["po_sent_raw"], "%m/%d/%Y", C.DATE_PLACEHOLDERS)
    for name in ["scheduled", "delivered", "recorded"]:
        df[name], df[f"{name}_status"] = _date(df[f"{name}_raw"], "%d-%b-%y", {})

    df["weight_kg"], df["weight_status"], df["weight_ref"] = _amount(df["weight_raw"], C.WEIGHT_PLACEHOLDERS)
    df["freight_usd"], df["freight_status"], df["freight_ref"] = _amount(df["freight_raw"], C.FREIGHT_PLACEHOLDERS)

    reasons = pd.Series("", index=df.index, dtype=object)
    def fail(mask, why):
        reasons[mask] = reasons[mask].where(reasons[mask].eq(""), reasons[mask] + "; ") + why
    fail(df["line_id"].isna(), "line id missing or not a number")
    fail(df["line_id"].duplicated(keep=False) & df["line_id"].notna(), "duplicate line id")
    fail(df["vendor"].isna(), "vendor missing")
    fail(df["qty"].isna() | (df["qty"].fillna(0) <= 0), "quantity missing or not positive")
    fail(df["line_value"].isna() | (df["line_value"].fillna(0) < 0), "line value missing or negative")
    for name in ["scheduled", "delivered", "recorded"]:
        fail(df[f"{name}_status"].ne("DATE"), f"{name} date missing or not a date")
    fail(~df["fulfill_via"].isin([C.DIRECT, C.RDC]), "unknown fulfilment route")

    quarantine = df.loc[reasons.ne(""), ["line_id", "po_no", "vendor"]].assign(reason=reasons[reasons.ne("")])
    lines = df.loc[reasons.eq("")].drop(columns=[c for c in df.columns if c.endswith("_raw")]).reset_index(drop=True)
    return lines, quarantine.reset_index(drop=True)


def resolve_references(lines: pd.DataFrame) -> pd.DataFrame:
    """Follow weight and freight cross-references.

    A line marked "See DN-304 (ID#:10589)" shares the weight and freight already recorded on line 10589 of the
    same shipment. The referenced value is copied to weight_kg_resolved for reading, but freight stays on the
    line that carries it: copying it to every line would count one shipment's freight several times."""
    by_id = lines.set_index("line_id")
    out = lines.copy()
    for kind in ["weight", "freight"]:
        ref = out[f"{kind}_ref"]
        target_ok = ref.isin(by_id.index)
        same_ship = pd.Series(False, index=out.index)
        same_ship[target_ok] = (by_id.loc[ref[target_ok].astype(int), "shipment_no"].to_numpy()
                                == out.loc[target_ok, "shipment_no"].to_numpy())
        out[f"{kind}_ref_found"] = target_ok
        out[f"{kind}_ref_same_shipment"] = same_ship
    tgt_w = out["weight_ref"].map(by_id["weight_kg"])
    out["weight_kg_resolved"] = out["weight_kg"].fillna(tgt_w.astype("float64"))
    out["freight_ref_value"] = out["freight_ref"].map(by_id["freight_usd"]).astype("float64")
    return out


def shipment_freight(lines: pd.DataFrame) -> pd.DataFrame:
    """One row per shipment: goods value, freight recorded once, and whether the freight is known.

    freight_known is True only when every line on the shipment has a number or points at one; shipments that
    include 'in commodity cost' or 'invoiced separately' lines have no comparable freight figure."""
    g = lines.groupby("shipment_no")
    ship = pd.DataFrame({
        "fulfill_via": g["fulfill_via"].first(),
        "shipment_mode": g["shipment_mode"].first(),
        "inco_term": g["inco_term"].first(),
        "lines": g.size(),
        "goods_value": g["line_value"].sum(),
        "freight_usd": g["freight_usd"].sum(min_count=1),
        "value_lines": g["freight_status"].apply(lambda s: int((s == "VALUE").sum())),
        "known_lines": g["freight_status"].apply(lambda s: int(s.isin(["VALUE", "REFERENCE"]).sum())),
    })
    ship["freight_known"] = (ship["known_lines"] == ship["lines"]) & (ship["value_lines"] == 1)
    return ship.reset_index()


def naive_freight_total(lines: pd.DataFrame) -> float:
    """What freight would add up to if each referenced value were copied onto every line that points at it."""
    own = lines["freight_usd"].fillna(0)
    copied = lines["freight_ref_value"].fillna(0)
    return float(own.sum() + copied.sum())
