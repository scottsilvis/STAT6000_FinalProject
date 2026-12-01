# Ridge follow-up results

Fixed λ = 10 gave the strongest pooled point estimates on the reused CV
splits. It improved overall AUC in all five repeats and NYU AUC in four.
The gain is exploratory because the earlier run on this cohort informed
the choice of 10. Corrected paired fold intervals also include zero.

| Ridge rule | Overall AUC | NYU AUC | NYU sensitivity | NYU specificity |
| --- | ---: | ---: | ---: | ---: |
| Pooled tuning | 0.7703 | 0.7093 | 49.6% | 74.5% |
| Fixed λ = 10 | 0.7845 | 0.7290 | 50.8% | 76.2% |
| One-SE tuning | 0.7438 | 0.7088 | 34.6% | 89.0% |
| NYU-weighted tuning | 0.7624 | 0.7055 | 48.5% | 79.2% |
| NYU-specific cutoff | 0.7703 | 0.7093 | 49.6% | 75.1% |

Fixed λ = 10 improved mean pooled AUC by 0.0141 overall and 0.0197
at NYU. The corresponding mean paired fold gains were 0.0044 overall
(approximate corrected 95% interval −0.0084 to 0.0173) and 0.0064 at
NYU (−0.0102 to 0.0229). Pooled AUC also compares subjects scored by
different fold models. The smaller fold-level gains suggest that part
of the pooled difference may reflect how scores compare across fits.

The mean inner AUC curve was nearly flat near its peak. Overall AUC was
0.7831 at λ = 3.16 and 0.7826 at λ = 10. NYU AUC was 0.7282 at both
λ = 10 and λ = 31.6 after rounding. The one-SE rule selected λ ≥ 100
in 20 of 25 folds and reduced overall AUC in every repeat. NYU-weighted
selection lowered overall AUC in every repeat and improved NYU AUC in
two of five. The cutoff rule selected thresholds from 0.288 to 0.695
with median 0.494 and left average NYU sensitivity unchanged.

Keep all-edge ridge. Fixed λ = 10 is the candidate to prespecify for
independent validation if a choice between penalty rules is still open.
The follow-up gives little reason to adopt NYU-specific tuning or the
particular threshold rule tested here. The previous Round 1 hidden-test
score was excluded from all evaluation and selection in this follow-up.

[Repeat metrics](repeat_metrics.csv) ·
[Paired deltas](paired_deltas.csv) ·
[Inner curves](inner_curves.csv) ·
[Figure](ridge_nyu.png)
