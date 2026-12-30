import pandas as pd

from posr import review as R


def _lines(**overrides):
    base = {
        "line_id": [1], "po_no": ["SCMS-1"], "vendor": ["Acme Ltd"], "managed_by": ["PMO - US"],
        "fulfill_via": ["Direct Drop"], "item": ["Widget, 10 pack"], "line_value": [100.0], "pack_price": [10.0],
        "pq_sent": [pd.Timestamp("2014-01-01")], "pq_status": ["DATE"], "po_sent": [pd.Timestamp("2014-01-10")],
        "po_status": ["DATE"], "scheduled": [pd.Timestamp("2014-03-01")], "delivered": [pd.Timestamp("2014-03-01")],
        "recorded": [pd.Timestamp("2014-03-01")], "shipment_mode": ["Air"], "insurance_usd": [1.0],
        "weight_status": ["VALUE"],
    }
    base.update(overrides)
    return pd.DataFrame(base)


def test_clean_line_has_no_issues():
    assert R.line_issues(_lines()).empty


def test_each_rule_fires_on_its_own_problem():
    cases = {
        "R01": {"recorded": [pd.Timestamp("2014-02-27")]},
        "R02": {"recorded": [pd.Timestamp("2014-04-15")]},
        "R03": {"po_sent": [pd.NaT], "po_status": ["NOT_CAPTURED"]},
        "R05": {"shipment_mode": [None]},
        "R06": {"line_value": [0.0]},
        "R09": {"po_sent": [pd.Timestamp("2014-03-05")], "delivered": [pd.Timestamp("2014-03-10")], "recorded": [pd.Timestamp("2014-03-10")]},
        "R10": {"pq_sent": [pd.Timestamp("2014-01-20")]},
        "R12": {"po_sent": [pd.Timestamp("2014-03-05")]},
    }
    for rule, change in cases.items():
        got = set(R.line_issues(_lines(**change))["rule"])
        assert rule in got, (rule, got)


def test_vendor_names_are_normalized_before_matching():
    assert R.normalize_name("ABBVIE LOGISTICS (FORMERLY ABBOTT LOGISTICS BV)") == "ABBVIE LOGISTICS"
    assert R.normalize_name("Aurobindo Pharma Limited") == R.normalize_name("AUROBINDO PHARMA LTD.")


def test_known_duplicate_vendor_pairs_are_found(out):
    pairs = {frozenset((a, b)) for a, b in zip(out["vendor_pairs"]["vendor_a"], out["vendor_pairs"]["vendor_b"])}
    assert frozenset(("ACCOUN NIGERIA LIMITED", "ACOUNS NIGERIA LTD")) in pairs
    assert frozenset(("ABBOTT LOGISTICS B.V.", "ABBVIE LOGISTICS (FORMERLY ABBOTT LOGISTICS BV)")) in pairs
