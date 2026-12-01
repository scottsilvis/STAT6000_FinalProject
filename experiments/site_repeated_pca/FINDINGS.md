# Site performance, repeated CV, and PCA + LDA

Tuned ridge had the highest mean pooled ROC AUC across five repeats
(0.770), followed by tuned PCA + LDA (0.766) and the original fixed lasso
(0.742). Ridge improved on the lasso in all five pooled comparisons, but
the corrected interval for the paired fold difference includes zero.
NYU was the hardest site for all three models by AUC.

## Repeated cross-validation

Metrics are means of five pooled out-of-fold estimates. Each repeat
covers the same 269 labeled participants using a different five-fold
partition. Threshold metrics use an ASD probability cutoff of 0.5.

| Model | ROC AUC | Repeat AUC range | Accuracy | Sensitivity | Specificity |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fixed lasso, λ = 0.01 | 0.742 | 0.700–0.774 | 0.680 | 0.634 | 0.722 |
| Tuned ridge | 0.770 | 0.743–0.783 | 0.692 | 0.636 | 0.743 |
| Tuned PCA + LDA | 0.766 | 0.736–0.787 | 0.696 | 0.653 | 0.735 |

Ridge's pooled AUC gain over lasso averaged 0.028 and ranged from 0.003
to 0.065 across repeats. Ridge won 21 of 25 paired folds, with a mean
fold AUC gain of 0.036 (approximate corrected 95% interval −0.014 to
0.087). PCA + LDA won 20 of 25 folds against lasso and had a mean fold
gain of 0.034 (−0.016 to 0.084). Using the same correction on the fold
CSV, ridge led tuned PCA + LDA by 0.002 (−0.031 to 0.036). The 25 folds
reuse subjects across repeats. Pooled AUC and fold-mean AUC answer
different questions because pooled AUC also compares scores from
different fitted models. [Paired results](paired_comparisons.csv) ·
[Fold metrics](fold_metrics.csv) · [Repeat figure](repeated_cv.png)

Ridge selected λ = 10 most often (9/25 folds). The chosen values ranged
from 0.001 to 31.6, with one selection at the lower grid boundary. The
spread indicates uncertainty about the preferred shrinkage strength.

## Site-specific performance

These are within-site metrics for held-out people scored by models
trained on all three sites. Values average the five repeat estimates.
AUC intervals in parentheses are 95% subject-bootstrap intervals
conditional on the existing fitted scores and site class counts.
The CSV includes intervals for all metrics.

| Site | n (ASD / controls) | Model | ROC AUC (95% interval) | Accuracy | Sensitivity | Specificity |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| NYU | 125 (52 / 73) | Fixed lasso | 0.697 (0.615–0.768) | 0.661 | 0.577 | 0.721 |
| NYU | 125 (52 / 73) | Tuned ridge | 0.709 (0.624–0.781) | 0.642 | 0.496 | 0.745 |
| NYU | 125 (52 / 73) | Tuned PCA + LDA | 0.716 (0.632–0.789) | 0.664 | 0.558 | 0.740 |
| UM_1 | 74 (36 / 38) | Fixed lasso | 0.759 (0.663–0.841) | 0.700 | 0.656 | 0.742 |
| UM_1 | 74 (36 / 38) | Tuned ridge | 0.825 (0.730–0.904) | 0.741 | 0.722 | 0.758 |
| UM_1 | 74 (36 / 38) | Tuned PCA + LDA | 0.817 (0.724–0.900) | 0.727 | 0.694 | 0.758 |
| USM | 70 (40 / 30) | Fixed lasso | 0.781 (0.671–0.871) | 0.694 | 0.690 | 0.700 |
| USM | 70 (40 / 30) | Tuned ridge | 0.795 (0.685–0.889) | 0.731 | 0.740 | 0.720 |
| USM | 70 (40 / 30) | Tuned PCA + LDA | 0.771 (0.659–0.871) | 0.720 | 0.740 | 0.693 |

Ridge detected about half of NYU ASD cases at the 0.5 cutoff
(sensitivity 0.496, interval 0.381–0.604), compared with 0.722 at UM_1
and 0.740 at USM. The wide intervals leave site differences imprecise.
The design estimates performance on new subjects from represented
sites. Transfer to a new site requires a site-held-out design.
[Site results](site_metrics.csv) · [Site figure](site_performance.png)

## PCA + LDA

Each candidate was evaluated within every inner split using a PCA fit
from that split's analysis subjects. The selected count was then refit
and scored in the outer fold. The fixed-count column is a descriptive
check on the same outer folds and can inform a future prespecified
comparison.

| Components | Mean inner-fold AUC | Selected (of 25) | Mean outer-fold AUC at fixed count |
| ---: | ---: | ---: | ---: |
| 40 | 0.768 | 2 | 0.774 |
| 80 | 0.781 | 10 | 0.791 |
| 120 | 0.777 | 6 | 0.778 |
| 160 | 0.780 | 7 | 0.779 |

Eighty components had the highest average inner AUC and the highest
descriptive fixed-count outer AUC. The inner advantage over 160 was
0.0013 and selections varied across folds. The 0.766 pooled AUC above
estimates the component-selection procedure. Treat the fixed-80 result
as exploratory if using these results to choose 80 for future work.
[Inner scores](inner_cv.csv) · [Fixed-count scores](pca_fixed_fold_metrics.csv)

## Review of the repository experiments

- The original R workflow uses diagnosis-stratified CV, fold-specific
  recipe preprocessing, and fixed lasso at λ = 0.01. The source code
  stratifies on diagnosis alone, despite wording elsewhere in
  `RESULTS.md` about preserving site proportions. This investigation
  uses site × diagnosis strata and solves the same fixed-penalty
  objective in Python, so historical scores are context and paired
  comparisons use the newly fitted baseline.
- The prior tuning scripts searched alpha and lambda. Their raw-edge
  baseline used a single-λ glmnet fit. The check-and-fit script also
  generates hidden-test predictions after its internal CV. The new
  run uses only labeled training rows and has its own fixed model grid.
- The prior preprocessing report observed that PCA + LDA often favored
  80, its grid maximum, motivating the wider grid. Its supervised
  screening ranked edges on full outer training sets before inner
  tuning, so inner validation labels could influence selection. Its
  documented fully nested recheck lowered the top-5,000-edge variant
  from 0.786 to 0.755 pooled AUC. This run fits every learned transform
  within each analysis split.
[Original validation](../../R/03_validation.R) ·
[Original lasso](../../R/04_logistic-regression.R) ·
[Earlier experiments](../README.md) ·
[Earlier preprocessing findings](../preprocessing_experiments_findings.md)

## Recommendations

Keep ridge as the default for an AUC-focused comparison and retain PCA +
LDA as a close alternative. The repeated CV results give both a higher
point estimate than the lasso, with considerable uncertainty about the
size of the improvement. Prespecify an 80-component comparison for any
new validation. If sensitivity at NYU matters, assess probability
calibration and choose a cutoff inside inner folds against a
prespecified sensitivity/specificity target. Use leave-one-site-out
validation if the target is transfer to a new acquisition site.
