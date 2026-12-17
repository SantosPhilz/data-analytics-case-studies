# Recreate the dashboard in Excel or BI tools

Import `output/monthly_kpis.csv` using Power Query with UTF-8. Define the combined month and region as a unique row key. Use a first-of-month date, whole-number counts, and fixed decimal currency after converting cents to dollars.

Power BI measures (rename the imported table to Monthly):

    Orders = SUM(Monthly[orders])
    Delivered = SUM(Monthly[delivered])
    On Time = SUM(Monthly[on_time])
    On-Time Rate = DIVIDE([On Time], [Delivered])
    Order Value = DIVIDE(SUM(Monthly[revenue_cents]), 100)

For Tableau, use `SUM([on_time]) / SUM([delivered])` guarded for zero deliveries. For Excel, insert a PivotTable with month on rows, region as slicer, and summed delivered and on-time counts. Calculate the ratio from those sums (GETPIVOTDATA or a Data Model measure); never average percentages across rows.

Use cards for orders, delivered, on-time rate and order value. Plot on-time rate by month against a 90% target. Filter by region. Validate the unfiltered order count against the source: 1,800 orders. Treat orders and delivered as different denominators, and order value as recorded value, not booked revenue.
