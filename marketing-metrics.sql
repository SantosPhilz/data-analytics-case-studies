-- Click-date cohorts; conversion revenue observed seven days after each click.
WITH eligible_clicks AS (
  SELECT o.order_id,o.customer_id,o.order_date,o.net_revenue,t.click_date,t.channel,t.geo,
         ROW_NUMBER() OVER (PARTITION BY o.order_id ORDER BY t.click_date DESC,t.touch_id DESC) AS priority
  FROM orders o JOIN clicks t ON t.customer_id=o.customer_id AND t.geo=o.geo
  WHERE julianday(o.order_date)-julianday(t.click_date) BETWEEN 0 AND 7
    AND julianday(o.order_date)<=julianday(:as_of)
), first_order AS (
  SELECT order_id,ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date,order_id) AS sequence
  FROM orders
), revenue_at_grain AS (
  SELECT click_date,channel,geo,COUNT(*) AS orders,
         SUM(CASE WHEN f.sequence=1 THEN 1 ELSE 0 END) AS new_customers,
         SUM(e.net_revenue) AS revenue
  FROM eligible_clicks e JOIN first_order f USING(order_id)
  WHERE priority=1 GROUP BY click_date,channel,geo
), rolled AS (
  SELECT substr(s.spend_date,1,7) AS period,s.channel,s.geo,SUM(s.spend) AS spend,
         SUM(COALESCE(r.orders,0)) AS orders,SUM(COALESCE(r.new_customers,0)) AS new_customers,
         SUM(COALESCE(r.revenue,0)) AS revenue
  FROM spend s LEFT JOIN revenue_at_grain r ON (s.spend_date,s.channel,s.geo)=(r.click_date,r.channel,r.geo)
  WHERE julianday(s.spend_date)+7<=julianday(:as_of)
  GROUP BY period,s.channel,s.geo
), trends AS (
  SELECT *,LAG(period) OVER gram AS prior_period,
         LAG(1.0*revenue/NULLIF(spend,0)) OVER gram AS prior_roas
  FROM rolled WINDOW gram AS (PARTITION BY channel,geo ORDER BY period)
)
SELECT *,1.0*revenue/NULLIF(spend,0) AS roas,1.0*spend/NULLIF(new_customers,0) AS cac
FROM trends ORDER BY period,channel,geo;
