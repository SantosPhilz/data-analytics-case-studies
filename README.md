# Philip Ajayi | Data analytics case studies

Data analysis samples. Data and example results are synthetic. No client or employer records are included.

**[Decision briefs](decision-briefs.md)**: see how the operations, marketing, and monitoring analyses turn the reported figures into concrete next steps.

| Project | Start here | Skills demonstrated |
| --- | --- | --- |
| Fulfillment performance | [Dashboard HTML](fulfillment-dashboard.html) (download and open in a browser), [KPI data](fulfillment-kpis.csv), [BI measures](bi-modeling-notes.md), [Python and SQL](fulfillment-pipeline.py) | Python, SQL, data QA, KPI design, reporting; Excel, Power Query, Tableau and Power BI implementation guidance |
| Farm-practice survey | [Research brief](survey-report.md), [Chart](regional_rates.svg), [R source](survey-analysis.R) | R, weighted survey estimates, regression, uncertainty and research communication |
| Document evidence retrieval and abstention | [Evaluation report](document-retrieval.md), [Holdout chart](retrieval-results.svg), [Runnable Python, labelled data and tests](document-retrieval-source.zip) | BM25, retrieval quality, abstention calibration, precision/coverage, decision-cost evaluation |
| Research evidence synthesis | [Decision brief](evidence-synthesis.md), [Forest and sensitivity plot](evidence-synthesis-forest.svg), [Runnable source, study summaries and tests](evidence-synthesis-source.zip) | Python, random-effects REML meta-analysis, modified Hartung–Knapp intervals, prediction intervals and leave-one-out sensitivity |
| Science-response evaluation | [Evaluation report](ai-evaluation-report.md), [Python evaluator](ai-rubric-evaluator.py) | Python, rubric design, AI quality assurance, rater agreement and error analysis |

**[Download the complete runnable source, fixtures, and tests](source-and-tests.zip).** Unzip it and follow the README in each project directory. The individual code previews above are excerpts from the complete project structure, not standalone downloads. The dashboard HTML itself is standalone.

Use the fulfillment case for a BI interview, the survey study for a research or policy role, and the evaluation project to discuss systematic AI error analysis.

## Additional case studies and workbook

| Project | Start here | Skills demonstrated |
| --- | --- | --- |
| Fashion retail return economics and margin reconciliation | [Decision brief](fashion-return-economics/README.md), [Live dashboard](https://santosphilz.github.io/fashion-returns-dashboard.html) · [Offline HTML](fashion-return-economics/fashion-returns-dashboard.html), [Contribution bridge](fashion-return-economics/outputs/contribution-bridge.svg), [SQLite audit](fashion-return-economics/reconciliation.sql) | Shipment-cohort maturity, partial returns, refund reconciliation, integer-cent contribution, data-quality quarantine, responsive BI and filtered CSV |
| Subscription revenue bridge and retention diagnostics | [Decision brief](subscription-revenue-bridge/README.md), [MRR and retention chart](subscription-revenue-bridge/subscription-bridge.svg), [SQLite query](subscription-revenue-bridge/bridge.sql), [Python and tests](subscription-revenue-bridge/subscription_bridge.py) | SQL window functions, subscription ledger revisions, as-of reporting, MRR/NRR/GRR, customer-level reconciliation and late-event audit |
| Service ticket resolution under competing outcomes | [Decision brief](ticket-competing-risks.md), [Outcome curves](ticket-risk-curves.svg), [Runnable Python](ticket_competing_risks.py), [Tests](test_ticket_competing_risks.py) | Time-to-event analysis, competing risks, Aalen–Johansen, censoring, bootstrap intervals and SLA reporting |
| Customer segmentation and behavioural analytics | [Decision brief](customer-segmentation.md), [Segment chart](customer-segmentation.svg), [Runnable Python](customer-segmentation.py), [Automated tests](test_customer_segmentation.py) | RFM, point-in-time features, k-means selection, resampling stability, refund reconciliation and future repeat-purchase evaluation |
| Cohort retention and return to use | [Analysis report](cohort-retention.md), [Cohort heatmap](cohort-retention-grid.png), [Lifecycle chart](cohort-retention-lifecycle.png), [Downloadable SQL, Python and tests](cohort-retention-source.zip) | SQL window functions, lifecycle metrics, event deduplication, cohort maturity and decision support |
| Matched-market campaign lift | [Decision brief](matched-market-lift.md), [Interactive dashboard](matched-market-lift.html) (download and open), [Contribution chart](matched-market-contribution.svg), [Tests](matched-market-test.js) | Randomized paired markets, incremental revenue, exact randomization inference, incremental ROAS and contribution sensitivity |
| Marketing campaign performance | [Attribution report](marketing-report.md), [Metrics CSV](marketing-metrics.csv), [SQLite queries](marketing-metrics.sql) | Python, SQL, cohort analysis, CAC, ROAS, and the difference between attributed and incremental sales |
| Spatial monitoring | [Open the interactive map](https://santosphilz.github.io/monitoring-explorer.html), [Static map](monitoring-map.svg), [Comparison CSV](monitoring-comparison.csv) | QGIS, spatial joins, maps, accessible data tables, and distinguishing unreported values from zero |
| Service accessibility and facility siting | [Decision brief](service-access.md), [Network map and sensitivity](service-access-results.png), [Python, CSV fixtures and tests](service-access-source.zip) | Shortest paths, capacity-constrained allocation, spatial decision support and resilience testing |
| Excel fulfillment dashboard | [Excel workbook](fulfillment-workbook.xlsx), [Workbook builder](build-fulfillment-workbook.py) | Excel formulas, structured tables, trend chart, and reconciliation against source data |

[Download the marketing and spatial source, fixtures, and tests](marketing-and-spatial-source.zip). The spatial folder includes the editable QGIS project and its relative datasource.

## Forecasting, experiments, and automation

| Project | Start here | Skills demonstrated |
| --- | --- | --- |
| Retail inventory replenishment | [Decision brief](inventory-replenishment.md), [Lead-time chart](inventory-lead-time.svg), [Runnable source and tests](inventory-replenishment-source.zip) | Python, forward backtesting, censored sales, service-level and holding-cost trade-offs |
| Weekly demand forecast | [Forecast report](forecast-report.md), [Holdout chart](holdout.svg), [Metrics CSV](forecast-metrics.csv) | R, seasonal baseline, count regression, rolling backtests, and holdout evaluation |
| Onboarding experiment | [Experiment brief](experiment-report.md), [Effect chart](effects.svg) | Python, randomized design, intention-to-treat analysis, confidence intervals, and launch guardrails |
| Monthly indicator refresh | [Audit report](indicator-refresh.md), [Result CSV](indicator-results.csv), [Sheets script](SheetsSample.gs) | Python ETL, JSON, schema validation, audit trails, and Google Apps Script |

[Download runnable source, fixtures, and tests for these samples](forecast-experiment-etl-source.zip).


## Regional reporting samples

- [Interactive regional heatmap](https://santosphilz.github.io/indicator-heatmap.html): compare rates across two rounds while separating missing reports from measured zeroes.
- [Two-wave Excel monitoring workbook](Monitoring_Sample.xlsx): formula-driven summaries, comparison chart and a matched-cohort nonresponse audit with separate sample data.
- [Workbook method and rebuild instructions](monitoring-workbook.md) · [Builder, tests, and dependencies](monitoring-workbook-source.zip).
