"""Load the cleaned tables into DuckDB and build the SQL views."""
from __future__ import annotations

import duckdb
import pandas as pd

from . import config as C

TABLE_COLS = {
    "po_lines": ["line_id", "po_no", "shipment_no", "project_code", "country", "managed_by", "fulfill_via",
                 "inco_term", "shipment_mode", "vendor", "product_group", "item", "qty", "line_value", "pack_price",
                 "pq_sent", "pq_status", "po_sent", "po_status", "scheduled", "delivered", "recorded",
                 "freight_usd", "freight_status", "weight_status"],
    "shipments": ["shipment_no", "fulfill_via", "shipment_mode", "inco_term", "lines", "goods_value",
                  "freight_usd", "freight_known"],
    "issues": ["line_id", "po_no", "vendor", "rule", "issue", "field", "priority", "owner", "detail"],
}


def connect(path=None) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(path) if path else ":memory:")


def run_sql(con, name: str) -> None:
    con.execute((C.SQL_DIR / name).read_text())


def load(con, lines: pd.DataFrame, shipments: pd.DataFrame, issues: pd.DataFrame) -> dict:
    """Create the tables, insert the frames, build the views. Returns row counts per table."""
    run_sql(con, "01_schema.sql")
    frames = {"po_lines": lines, "shipments": shipments, "issues": issues}
    for table, df in frames.items():
        src = df[TABLE_COLS[table]].copy()
        for col in ("pq_sent", "po_sent", "scheduled", "delivered", "recorded"):
            if col in src:
                src[col] = src[col].dt.date
        con.register("src_frame", src)
        con.execute(f"INSERT INTO {table} SELECT * FROM src_frame")
        con.unregister("src_frame")
    for view in ("02_lifecycle.sql", "03_supplier_scorecard.sql", "04_price_benchmark.sql"):
        run_sql(con, view)
    return {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in frames}


def df(con, sql: str) -> pd.DataFrame:
    return con.execute(sql).df()
