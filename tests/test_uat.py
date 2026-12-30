"""Acceptance tests written from the reviewer's point of view: each one is a condition a supply chain reviewer would check."""
import pandas as pd

from posr import config as C
from posr.stats import wilson


def test_u01_every_raw_row_is_accounted_for(out):
    o = out["overview"]
    assert o["lines"] + o["quarantined"] == o["raw_rows"] == 10324


def test_u02_scorecard_reconciles_to_vendor_po_lines(out):
    d = out["lines"][out["lines"]["fulfill_via"] == C.DIRECT]
    sc = out["scorecard"]
    assert int(sc["lines"].sum()) == len(d)
    assert abs(sc["spend"].sum() - d["line_value"].sum()) < 0.01
    assert abs(sc["spend_share"].sum() - 1) < 1e-9


def test_u03_on_time_rate_matches_a_hand_count(out):
    d = out["lines"][out["lines"]["fulfill_via"] == C.DIRECT]
    hand = (d["delivered"] <= d["scheduled"]).mean()
    assert abs(out["ontime"]["overall"]["rate"] - hand) < 1e-12
    v = d[d["vendor"] == "Orgenics, Ltd"]
    row = out["scorecard"].set_index("vendor").loc["Orgenics, Ltd"]
    assert row["lines"] == len(v) and row["on_time_lines"] == int((v["delivered"] <= v["scheduled"]).sum())


def test_u04_below_overall_means_the_whole_interval_is_below(out):
    sc = out["scorecard"]
    rate = out["ontime"]["overall"]["rate"]
    for r in sc[sc["on_time_flag"] == "Below overall"].itertuples():
        assert r.hi < rate and (r.lo, r.hi) == wilson(int(r.on_time_lines), int(r.lines))
    assert not sc.loc[~sc["scored"], "on_time_flag"].isin(["Below overall", "Above overall"]).any()


def test_u05_every_follow_up_has_an_owner_and_priority(out):
    iss = out["issues"]
    assert iss["owner"].str.len().gt(0).all()
    assert set(iss["priority"]) <= {"High", "Medium", "Low"}
    assert out["follow_up"]["records"].sum() == len(iss)


def test_u06_freight_is_counted_once_per_shipment(out):
    ship = out["shipments"]
    assert (ship["value_lines"] <= 1).all()
    known = ship[ship["freight_known"]]
    lines = out["lines"]
    assert abs(known["freight_usd"].sum() - lines[lines["shipment_no"].isin(known["shipment_no"])]["freight_usd"].sum()) < 0.01


def test_u07_price_errors_are_left_out_of_the_price_comparison(out):
    flagged = set(out["issues"].loc[out["issues"]["rule"] == "R13", "line_id"].dropna().astype(int))
    assert flagged, "expected at least one price entry error"
    assert out["price"]["spend_above_low"] >= 0
    assert (out["price_items"]["max_ratio"] < C.PRICE_OUTLIER_X).all()


def test_u08_lifecycle_times_skip_impossible_date_orders(out):
    assert out["lifecycle"]["excluded_order_lines"] == len(
        set(out["issues"].loc[out["issues"]["rule"].isin(["R09", "R10", "R12"]), "line_id"].dropna()))
    lt = out["lifecycle_table"]
    assert (lt["median_days"] >= 0).all()


def test_u09_all_data_checks_pass(out):
    assert out["checks"]["passed"].all(), out["checks"][~out["checks"]["passed"]]
