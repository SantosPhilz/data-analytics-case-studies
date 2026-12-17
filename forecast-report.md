# Weekly service demand | Synthetic forecasting demo

**Fictional client brief:** A service planner wants four-week-ahead demand estimates to support staffing. These are simulated counts, not real requests.

**Validation choice:** Poisson trend + season, selected by MAE before assessing held-out weeks.
**Holdout:** Selected-model MAE 11.10 requests/week versus 21.10 for seasonal naive, over 52 weeks.

![Holdout forecasts and observed requests](holdout.svg)

Evaluate using four-week blocks. Train through the origin only; future dates supply calendar features, never future counts. Once a block is observed, it can enter training for the next block. This is a rolling operational holdout, not a single 52-week projection.
Use the simulation to illustrate model selection and realistic update cadence, not to make staffing decisions. No closures, holidays, backlog, weekly calendar disruptions, external drivers, or forecast interval calibration are modeled. The simulator contains seasonality and trend by construction.
