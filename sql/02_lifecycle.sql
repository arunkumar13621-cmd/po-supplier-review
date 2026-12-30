-- One row per vendor PO line with the time spent in each step of the purchase order lifecycle.
CREATE OR REPLACE VIEW po_lifecycle AS
SELECT
    line_id, po_no, vendor, product_group, shipment_mode, inco_term, line_value,
    CASE WHEN pq_sent IS NOT NULL AND po_sent IS NOT NULL THEN date_diff('day', pq_sent, po_sent) END AS quote_to_po_days,
    CASE WHEN po_sent IS NOT NULL THEN date_diff('day', po_sent, scheduled) END                  AS planned_lead_days,
    CASE WHEN po_sent IS NOT NULL THEN date_diff('day', po_sent, delivered) END                  AS actual_lead_days,
    date_diff('day', scheduled, delivered)                                                     AS slip_days,
    date_diff('day', delivered, recorded)                                                      AS record_lag_days,
    delivered <= scheduled                                                                     AS on_time
FROM po_lines
WHERE fulfill_via = 'Direct Drop';
