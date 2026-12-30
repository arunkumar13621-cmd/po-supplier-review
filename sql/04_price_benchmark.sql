-- Same item bought from two or more vendors in the same year: compare each vendor's average pack price with the
-- lowest one paid that year. Lines flagged as price entry errors (rule R13) are left out.
-- "Spend above lowest" is an upper bound on savings, not a forecast.
CREATE OR REPLACE VIEW price_benchmark AS
WITH vp AS (
    SELECT item, year(scheduled) AS yr, vendor,
           sum(qty) AS qty, sum(line_value) AS spend, count(*) AS lines,
           sum(line_value) / sum(qty) AS avg_pack_price
    FROM po_lines
    WHERE fulfill_via = 'Direct Drop' AND line_value > 0
      AND line_id NOT IN (SELECT line_id FROM issues WHERE rule = 'R13' AND line_id IS NOT NULL)
    GROUP BY item, yr, vendor
),
iy AS (
    SELECT item, yr, count(*) AS vendors, min(avg_pack_price) AS low_price, max(avg_pack_price) AS high_price
    FROM vp GROUP BY item, yr
)
SELECT vp.*, iy.vendors, iy.low_price, iy.high_price,
       vp.spend - vp.qty * iy.low_price AS spend_above_low
FROM vp JOIN iy USING (item, yr)
WHERE iy.vendors >= 2;
