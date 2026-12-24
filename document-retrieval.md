# Document evidence retrieval and abstention

**Sample | AI quality evaluation and operational risk**

An internal policy search tool should return evidence that helps a staff member answer a question, not simply return the most similar document. An HR or procurement question can share terms with a policy while asking something the source does not cover. This experiment evaluates a retrieval layer suitable for a document assistant before introducing any language model.

![Comparison of holdout precision, coverage and unsupported acceptance](retrieval-results.svg)

## Decision

Use an evidence candidate only when both the best lexical match and its advantage over the next result clear development-set thresholds. Route other queries to clarification or a reviewer. Even an accepted citation remains a candidate; the excerpt is not a generated answer or a substitute for checking policy.

The five-to-one error-cost example favours reducing unsupported citations over coverage. It would be inappropriate to claim that the resulting system is production-ready: the reserved evaluation still contained four accepted unsupported questions.

## Data

The original synthetic sample contains 16 short operational policy passages, each with a stable identifier, and 56 analyst questions. There are no employer documents, external policy claims, confidential data or genuine client outcomes. The sample covers procurement, travel, reporting, incident response, data access, survey consent and retention.

The development set contains 16 answerable and eight unsupported questions. The reserved holdout contains 22 answerable and ten unsupported questions, including paraphrases, acronyms, different wording, and misleading terms. Each answerable query has one expected evidence passage; unsupported questions have no valid passage. All data and labels are in the downloadable source.

## Method

1. Tokenize the title and body, excluding a small fixed stopword list. Fit BM25 corpus statistics without query labels. The scoring implementation uses k1 = 1.2 and b = 0.75.
2. Compare the top BM25 result with a small explicit operations vocabulary expansion (e.g. vendor → supplier, DPO → privacy officer). Preserve lexical terms as well as additions.
3. For the third method, compute the top score and the margin over the runner-up. Select a pair of thresholds on the 24 development examples only. The finite grid evaluates score floors 0–12 and margin floors 0–3 in steps of 0.5. Minimize the illustrative cost of five per false citation and one per unanswered answerable question; ties favour correct citations and then stricter thresholds.
4. Freeze the thresholds (score 5.0, margin 2.5), then evaluate all three methods on the 32 reserved queries. Return a passage ID and verbatim text, or abstain. No LLM is called.

## Evaluation results

| Locked holdout (32 queries) | BM25 top result | Alias expansion | Calibrated abstention |
| --- | ---: | ---: | ---: |
| Accepted citations | 30 | 30 | 19 |
| Correct accepted citations | 20 | 21 | 15 |
| Wrong or unsupported accepted citations | 10 | 9 | 4 |
| Precision among accepted | 66.7% | 70.0% | 78.9% |
| Correct citation recall on answerable queries | 90.9% | 95.5% | 68.2% |
| Coverage | 93.8% | 93.8% | 59.4% |
| Unsupported queries accepted | 8/10 | 8/10 | 4/10 |
| Expected evidence in top 3 (answerable only) | 22/22 | 22/22 | 22/22 |
| Exact accept/abstain decision accuracy | 68.8% | 71.9% | 65.6% |
| Illustrative decision cost | 50 | 45 | 27 |

The calibrated version cuts false citations from 10 to four, but abandons seven of the 22 answerable questions. Its exact decision accuracy is lower than the non-abstaining versions, showing why overall accuracy alone can be misleading. The domain alias expansion improves answerable retrieval by one query relative to baseline here. The cost reduction is an illustration of the assumed penalty, **not an observed monetary saving**.

Reviewing individual errors is important. The calibrated system wrongly returns travel guidance when asked about reimbursement for visas, and returns breach guidance for a missing laptop where the question specifically says a breach is not established. It also returns a travel submission policy in response to a question about penalties, despite the policy not defining a penalty. A retrieval similarity score is not a probability that the question is answered. A follow-on step would evaluate a separate passage entailment model and assess queries requiring more than one document.

Conversely, an answerable request about a first-time supplier phone check is rejected because the lexical evidence is not strong enough under the selected score and margin. Clarification, better document indexing, or semantic retrieval may improve recall without increasing false citations.

## Reproduce

[Download the source, labelled data, outputs and tests](document-retrieval-source.zip). Extract and run from its root (Python 3.10+; standard library only):

```bash
python retrieval.py
python -m unittest -v
python retrieval.py --query "Report personal data breach to privacy officer"
```

The generated files are `outputs/metrics.json`, `outputs/query-audit.csv`, and `outputs/retrieval-results.svg`. The CSV contains a row per query and method, the expected evidence, retrieved document (if accepted), score, margin, rank and correctness. All 12 tests passed, including absence of holdout label leakage into threshold selection, empty-query and tie abstention, deterministic regeneration, and metric reconciliation.

## Limitations and next test

This is a small, deliberately constructed corpus and both query sets are authored from it. The holdout is reserved from threshold selection, not an independent production dataset. Thresholds, vocabulary and costs are domain-specific and must not be copied blindly to another system. Some questions could need multiple excerpts in a larger corpus, so future evaluation should allow multiple gold passages. A production review would need independently labelled questions, realistic document revisions and access filters, query confidentiality, adversarial and multi-document examples, evidence entailment and grounded generation, and uncertainty estimates for the error rates.
