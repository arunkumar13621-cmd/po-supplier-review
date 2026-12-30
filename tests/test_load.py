import pandas as pd

from posr import config as C
from posr import load as L


def _raw_sample():
    raw = L.read_raw()
    return raw.head(50).copy()


def test_placeholders_become_status_codes():
    lines, _ = L.standardize(L.read_raw())
    assert set(lines["pq_status"]) == {"DATE", "PRE_PQ", "NOT_CAPTURED"}
    assert set(lines["po_status"]) == {"DATE", "FROM_RDC", "NOT_CAPTURED"}
    assert set(lines["freight_status"]) == {"VALUE", "REFERENCE", "IN_COMMODITY_COST", "INVOICED_SEPARATELY"}
    # A status code never sits next to a parsed value.
    assert lines.loc[lines["pq_status"] != "DATE", "pq_sent"].isna().all()
    assert lines.loc[lines["freight_status"] != "VALUE", "freight_usd"].isna().all()


def test_na_shipment_mode_is_missing_not_a_mode():
    lines, _ = L.standardize(L.read_raw())
    assert "N/A" not in set(lines["shipment_mode"].dropna())
    assert lines["shipment_mode"].isna().sum() == 360


def test_bad_rows_go_to_quarantine_with_a_reason():
    raw = _raw_sample()
    raw.loc[0, "qty"] = "0"
    raw.loc[1, "delivered_raw"] = "not a date"
    raw.loc[2, "line_id"] = raw.loc[3, "line_id"]
    lines, q = L.standardize(raw)
    assert len(lines) + len(q) == len(raw)
    reasons = " | ".join(q["reason"])
    assert "quantity" in reasons and "delivered date" in reasons and "duplicate line id" in reasons


def test_references_resolve_inside_the_same_shipment():
    lines, _ = L.standardize(L.read_raw())
    lines = L.resolve_references(lines)
    refs = lines[lines["freight_status"] == "REFERENCE"]
    assert len(refs) == 2445
    assert refs["freight_ref_found"].all() and refs["freight_ref_same_shipment"].all()


def test_copying_referenced_freight_would_double_count():
    lines, _ = L.standardize(L.read_raw())
    lines = L.resolve_references(lines)
    ship = L.shipment_freight(lines)
    correct = lines["freight_usd"].sum()
    assert abs(ship["freight_usd"].sum() - correct) < 0.01
    assert L.naive_freight_total(lines) > correct * 1.5


def test_checksum_guard_catches_a_changed_file(tmp_path, monkeypatch):
    bad = tmp_path / "raw.csv"
    bad.write_bytes(C.RAW_FILE.read_bytes() + b"\n")
    monkeypatch.setattr(C, "RAW_FILE", bad)
    try:
        L.verify_raw()
    except ValueError as e:
        assert "checksum" in str(e)
    else:
        raise AssertionError("changed file was accepted")
