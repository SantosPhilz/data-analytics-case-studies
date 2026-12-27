# Evidence synthesis and replication prioritisation

**Research and statistical analysis sample.** All study summaries in this repository were created for this analytical sample. They are not extracted from published trials and are not estimates of the performance of any real intervention, employer or client.

## Decision and recommendation

A research team has a limited replication budget. It must decide whether to test an agronomic input more widely, restrict further work to a promising production setting, or conclude that the available evidence is sufficiently consistent for broad deployment. Nine independent, two-arm study summaries provide a controlled example of the analytical trade-off.

The geometric mean treatment-to-control yield ratio is 1.060, or **+6.0%**. The modified Hartung–Knapp 95% confidence interval for the mean effect is **-0.1% to +12.4%**. There is substantial heterogeneity in the sample (I² = 74.9%); the approximate 95% prediction interval for a new comparable study's true effect is **-10.1% to +24.9%**. The mean is therefore not a reliable promise of local benefit.

The decision is to **prioritise a stratified replication experiment rather than a blanket rollout**. The sample low-input group has stronger effects than the high-input group, but the groups have only five and four studies, respectively. Test the setting-by-treatment interaction prospectively and predefine the smallest decision-relevant improvement after costs. Do not select only studies with statistically significant results.

## Results

![Forest plot and leave-one-out sensitivity](evidence-synthesis-forest.svg)

| Quantity | Estimate |
| --- | ---: |
| Studies | 9 |
| Pooled response change | +6.0% |
| 95% confidence interval | -0.1% to +12.4% |
| Between-study variance, log-ratio scale | 0.00419 |
| Cochran Q (8 degrees of freedom) | 31.81 |
| I² | 74.9% |
| Approximate 95% prediction interval | -10.1% to +24.9% |
| Range of leave-one-out point estimates | +4.3% to +7.3% |

Every omission retains a positive average estimate. Omitting S03 gives the smallest mean (+4.3%); omitting S06 gives the largest (+7.3%). That change is not a justification for dropping either study. Two of nine leave-one-out intervals exclude zero, while the full-sample interval does not: uncertainty and study composition matter.

Exploratory setting-specific summaries (independently estimated heterogeneity):

| Setting | Studies | Response change | 95% modified HK CI |
| --- | ---: | ---: | ---: |
| Low-input | 5 | +11.1% | +3.8% to +18.9% |
| High-input | 4 | +0.1% | -7.5% to +8.3% |

The subgroup difference is **not** a tested causal interaction. These exploratory values can help prioritise validation, not establish effect modification.

## Data and method

[studies.csv](evidence-synthesis-studies.csv) contains one row per independent comparison. Both arms use mean yield (positive continuous values, in the same units), standard deviation and sample size. The setting is a pre-assigned sample attribute. There is no sharing of control groups, repeated measurements or cluster dependence in this example. Missing, invalid and duplicate study IDs are rejected; the code does not impute arm summaries.

For study i, the effect is the natural log of the ratio of treatment to control means. The independent-arm delta-method sampling variance is the sum of SD²/(n × mean²) across arms. This permits combining proportional responses on a common scale. Positive effects indicate increased yield. The log-scale pooled mean is back-transformed as 100 × (exp(mean) − 1).

The random-effects model assumes independent estimates, with within-study variance fixed at the computed sampling variance and between-study variance tau² estimated by restricted maximum likelihood (REML). At any tau², inverse-variance weights are 1/(v_i + tau²). The optimizer compares the non-negative boundary tau² = 0 explicitly against the interior optimum. The pooled standard error uses a modified Hartung–Knapp variance correction with the scale factor truncated below at 1; the 95% interval uses a Student t quantile with k−1 degrees of freedom. Cochran Q and I² are based on the conventional common-effect inverse sampling variance weights.

The approximate prediction interval uses the estimated tau² plus pooled mean variance and a t quantile with k−2 degrees of freedom. It describes variation in a new underlying effect under the exchangeability assumption, not the uncertainty of the observed estimate in a future trial. A future observed effect would also include its sampling variance. All leave-one-out fits re-estimate tau² and the correction, rather than holding full-sample weights fixed.

## Reproduce

Python 3.12 was used with the recorded package versions. [Download the complete runnable source, fixtures and tests](evidence-synthesis-source.zip), extract the archive to a directory, and run from there:

```sh
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python synthesis.py
python -m unittest -v test_synthesis
```

- [Analysis code and unit tests](evidence-synthesis-source.zip)
- [Synthetic study-level arm data](evidence-synthesis-studies.csv)
- [Machine-readable results](evidence-synthesis-results.json)
- [Vector figure](evidence-synthesis-forest.svg)

The tests include an equal-variance analytic REML solution, a boundary at zero heterogeneity, arm reversal, scale conversion, invalid summaries, duplicate IDs, study-order invariance, interval width and a numerical snapshot of the sample. No internet calls are made at runtime.

## Interpretation and limitations

Nine sample studies cannot support robust moderator inference or publication-bias diagnostics. Prediction intervals are sensitive to estimated heterogeneity, especially at this sample size, so the approximate interval should be treated as a transfer-risk indicator rather than exact coverage. Between-study differences could reflect population, intervention intensity or study design; the setting labels alone do not identify their causes. Delta-method variance is an approximation and relies on positive means and sufficiently precise independent-arm summaries. For real data, check trial quality, shared controls and clustering before pooling, harmonise yield measurement and comparators, pre-register inclusion rules, and assess missing and selectively reported outcomes. The sample is a method demonstration, not a systematic review or evidence base for a real deployment decision.

### Method references

- [Hedges, Gurevitch & Curtis (1999), *The meta-analysis of response ratios in experimental ecology*](https://doi.org/10.1890/0012-9658%281999%29080%5B1150%3ATMAORR%5D2.0.CO%3B2).
- [Röver, Knapp & Friede (2015), *Hartung-Knapp-Sidik-Jonkman approach and its modification for random-effects meta-analysis with few studies*](https://doi.org/10.1186/s12874-015-0091-1).
- [Higgins, Thompson & Spiegelhalter (2009), *A re-evaluation of random-effects meta-analysis*](https://doi.org/10.1111/j.1467-985X.2008.00552.x).
