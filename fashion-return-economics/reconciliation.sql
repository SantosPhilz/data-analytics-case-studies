-- Independent shipment/return reconciliation against the CSV fixture.
-- Bind :cutoff in ISO YYYY-MM-DD. Monetary columns are integer cents.
-- This query assumes the published CSV schema has already been type-checked.
-- SQL derives the known-line quarantine, rather than consuming Python's list.
WITH observed_sales AS (
  SELECT DISTINCT * FROM shipments WHERE ship_date <= :cutoff
),
observed_returns AS (
  SELECT DISTINCT * FROM returns WHERE request_date <= :cutoff
),
conflicts AS (
  SELECT return_id FROM observed_returns GROUP BY return_id HAVING COUNT(*) > 1
),
attached AS (
  SELECT r.*, s.ship_date, s.units AS shipped_units,
         s.unit_price_cents, s.unit_cost_cents
  FROM observed_returns r JOIN observed_sales s USING (line_id)
),
bad AS (
  SELECT DISTINCT a.line_id
  FROM attached a
  WHERE a.return_id IN (SELECT return_id FROM conflicts)
     OR a.return_id = ''
     OR a.request_date < a.ship_date
     OR a.request_date > date(a.ship_date, '+30 days')
     OR (a.received_date <> '' AND a.received_date < a.request_date)
     OR (a.refund_date <> '' AND
          (a.received_date = '' OR a.refund_date < a.received_date))
     OR a.units <= 0 OR a.restock_units < 0 OR a.restock_units > a.units
     OR a.processing_cents < 0 OR a.refund_cents <> a.units * a.unit_price_cents
     OR (a.received_date = '' AND
          (a.restock_units <> 0 OR a.processing_cents <> 0 OR a.refund_date <> ''))
     OR a.reason NOT IN ('Fit / sizing','Changed mind','Quality issue','Not as described','Other')
),
excess AS (
  SELECT line_id FROM attached
  WHERE return_id NOT IN (SELECT return_id FROM conflicts)
    AND line_id NOT IN (SELECT line_id FROM bad)
  GROUP BY line_id HAVING SUM(units) > MAX(shipped_units)
),
clean_sales AS (
  SELECT * FROM observed_sales
  WHERE line_id NOT IN (SELECT line_id FROM bad UNION SELECT line_id FROM excess)
),
line_returns AS (
  SELECT r.line_id,
         SUM(CASE WHEN r.received_date <> '' AND r.received_date <= :cutoff
                  THEN r.units ELSE 0 END) AS returned,
         SUM(CASE WHEN r.received_date <> '' AND r.received_date <= :cutoff
                  THEN r.refund_cents ELSE 0 END) AS reversal,
         SUM(CASE WHEN r.received_date <> '' AND r.received_date <= :cutoff
                  THEN r.restock_units ELSE 0 END) AS restocked,
         SUM(CASE WHEN r.received_date <> '' AND r.received_date <= :cutoff
                  THEN r.restock_units*s.unit_cost_cents ELSE 0 END) AS recovered_cost,
         SUM(CASE WHEN r.received_date <> '' AND r.received_date <= :cutoff
                  THEN r.processing_cents ELSE 0 END) AS processing,
         SUM(CASE WHEN r.received_date <> '' AND r.received_date <= :cutoff
                    AND r.refund_date <> '' AND r.refund_date <= :cutoff
                  THEN r.refund_cents ELSE 0 END) AS refunded,
         SUM(CASE WHEN r.received_date = '' OR r.received_date > :cutoff
                  THEN r.units ELSE 0 END) AS open_units
  FROM observed_returns r JOIN clean_sales s USING (line_id)
  GROUP BY r.line_id
),
ledger AS (
  SELECT s.line_id, substr(s.ship_date,1,7) AS month, s.category, s.channel,
         date(s.ship_date,'start of month','+1 month','-1 day','+45 days') <= :cutoff AS mature,
         s.units, s.units*s.unit_price_cents AS gross,
         s.units*s.unit_cost_cents AS cogs, s.outbound_cents AS outbound,
         coalesce(r.returned,0) AS returned, coalesce(r.reversal,0) AS reversal,
         coalesce(r.restocked,0) AS restocked, coalesce(r.recovered_cost,0) AS recovered_cost,
         coalesce(r.processing,0) AS processing, coalesce(r.refunded,0) AS refunded,
         coalesce(r.open_units,0) AS open_units
  FROM clean_sales s LEFT JOIN line_returns r USING(line_id)
)
SELECT month, category, channel, mature, COUNT(*) AS lines, SUM(units) AS units,
       SUM(gross) AS gross, SUM(cogs) AS cogs, SUM(outbound) AS outbound,
       SUM(returned) AS returned, SUM(reversal) AS reversal, SUM(recovered_cost) AS recovered_cost,
       SUM(processing) AS processing, SUM(refunded) AS refunded,
       SUM(reversal-refunded) AS pending_refund, SUM(open_units) AS open_units,
       SUM(restocked) AS restocked, SUM(gross-reversal) AS net,
       SUM(gross-cogs-outbound) AS pre_contribution,
       SUM(gross-cogs-outbound-reversal+recovered_cost-processing) AS contribution
FROM ledger
GROUP BY month, category, channel, mature
ORDER BY month, category, channel, mature;
