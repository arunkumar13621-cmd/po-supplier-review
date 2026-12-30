-- Supplier scorecard for vendor POs (direct drop). Freight is taken from whole shipments whose freight is known,
-- so a shipment's freight is counted once however many lines it has.
CREATE OR REPLACE VIEW supplier_scorecard AS
WITH lines AS (
    SELECT vendor,
           count(*)                                   AS lines,
           count(DISTINCT po_no)                      AS pos,
           sum(line_value)                            AS spend,
           sum(CASE WHEN on_time THEN 1 ELSE 0 END)   AS on_time_lines,
           median(slip_days) FILTER (WHERE slip_days > 0) AS median_days_late,
           median(actual_lead_days)                   AS median_lead_days
    FROM po_lifecycle
    GROUP BY vendor
),
ship AS (
    SELECT l.vendor,
           sum(s.freight_usd)  AS freight_usd,
           sum(s.goods_value)  AS freight_goods_value,
           count(*)            AS freight_shipments
    FROM shipments s
    JOIN (SELECT DISTINCT shipment_no, vendor FROM po_lines WHERE fulfill_via = 'Direct Drop') l USING (shipment_no)
    WHERE s.freight_known AND s.fulfill_via = 'Direct Drop'
    GROUP BY l.vendor
),
iss AS (
    SELECT vendor, count(DISTINCT line_id) AS lines_with_issue
    FROM issues WHERE line_id IS NOT NULL AND priority IN ('High', 'Medium')
    GROUP BY vendor
)
SELECT lines.*,
       spend / sum(spend) OVER ()                       AS spend_share,
       on_time_lines::DOUBLE / lines                    AS on_time_rate,
       ship.freight_usd, ship.freight_goods_value, ship.freight_shipments,
       ship.freight_usd / nullif(ship.freight_goods_value, 0) AS freight_share,
       coalesce(iss.lines_with_issue, 0)                AS lines_with_issue
FROM lines
LEFT JOIN ship USING (vendor)
LEFT JOIN iss USING (vendor)
ORDER BY spend DESC;
