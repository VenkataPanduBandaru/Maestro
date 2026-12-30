# KPI: Active customers
Definition: count of distinct customers with at least one PURCHASE transaction in the last 90 days. A customer is linked to transactions through SAMPLE_ACCOUNTS.
Grain: day snapshot, region, tier.
Refresh: daily.
Owner: Customer analytics.
Note: customers with only refunds in the window are not active.
