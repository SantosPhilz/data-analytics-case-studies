-- One row per account with a positive opening or closing balance.
-- :start is inclusive, :end is exclusive, :known_through is inclusive (ingestion date).
WITH revision_rank AS (
    SELECT *, ROW_NUMBER() OVER (
      PARTITION BY subscription_id, effective_date
      ORDER BY revision DESC
    ) AS revision_rank
    FROM subscription_event
    WHERE known_on <= :known_through AND effective_date < :end
),
canonical AS (
    SELECT * FROM revision_rank WHERE revision_rank = 1
),
opening_rank AS (
    SELECT *, ROW_NUMBER() OVER (
      PARTITION BY subscription_id ORDER BY effective_date DESC
    ) AS state_rank
    FROM canonical WHERE effective_date < :start
),
closing_rank AS (
    SELECT *, ROW_NUMBER() OVER (
      PARTITION BY subscription_id ORDER BY effective_date DESC
    ) AS state_rank
    FROM canonical
),
opening AS (
    SELECT account_id, SUM(mrr_cents) AS mrr
    FROM opening_rank WHERE state_rank = 1 GROUP BY account_id
),
closing AS (
    SELECT account_id, SUM(mrr_cents) AS mrr
    FROM closing_rank WHERE state_rank = 1 GROUP BY account_id
),
prior_activity AS (
    SELECT DISTINCT account_id
    FROM canonical WHERE effective_date < :start AND mrr_cents > 0
),
account_union AS (
    SELECT account_id FROM opening
    UNION SELECT account_id FROM closing
),
balances AS (
    SELECT a.account_id, COALESCE(o.mrr,0) AS opening_cents,
           COALESCE(c.mrr,0) AS closing_cents,
           CASE WHEN p.account_id IS NULL THEN 0 ELSE 1 END AS had_prior_activity
    FROM account_union a
    LEFT JOIN opening o ON o.account_id = a.account_id
    LEFT JOIN closing c ON c.account_id = a.account_id
    LEFT JOIN prior_activity p ON p.account_id = a.account_id
)
SELECT account_id, opening_cents, closing_cents, had_prior_activity,
       CASE
         WHEN opening_cents = 0 AND closing_cents > 0 AND had_prior_activity = 0 THEN 'new'
         WHEN opening_cents = 0 AND closing_cents > 0 THEN 'reactivation'
         WHEN opening_cents > 0 AND closing_cents = 0 THEN 'churn'
         WHEN closing_cents > opening_cents THEN 'expansion'
         WHEN closing_cents < opening_cents THEN 'contraction'
         ELSE 'unchanged'
       END AS movement,
       closing_cents - opening_cents AS movement_cents
FROM balances
WHERE opening_cents > 0 OR closing_cents > 0
ORDER BY account_id;
