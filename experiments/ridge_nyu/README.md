# Ridge penalty selection and NYU performance

From the repository root, use the Python environment documented in
[the repeated-CV experiment](../site_repeated_pca/README.md).

```sh
MPLBACKEND=Agg .venv/bin/python experiments/ridge_nyu/run.py
```

All comparisons use the previous experiment's five repeated five-fold outer
splits, site × diagnosis stratification, inner five-fold splits, 13-value
lambda grid, and all-edge ridge logistic model. Fit preprocessing separately
on the analysis subjects in every inner and outer split. Choose settings from
inner validation scores before scoring outer assessments. Subject-level
predictions stay in memory.

| Rule | Selection |
| --- | --- |
| Pooled tuning | Maximize mean inner-fold overall AUC |
| Fixed λ = 10 | Use 10 in every outer fold. This candidate came from the prior run on the same cohort, so its comparison is exploratory |
| One-SE tuning | Take the strongest penalty within one inner-fold standard error of the peak overall AUC |
| NYU-weighted tuning | Maximize the equally weighted mean of overall and NYU inner-fold AUCs. This changes penalty selection while retaining the same training subjects and model |
| NYU cutoff | Reuse pooled tuning scores and choose a threshold from pooled inner held-out NYU scores to maximize Youden's J subject to at least 70% inner specificity. The other sites use 0.5 |

AUC ties favor larger penalties. Threshold ties favor higher cutoffs. The
specificity constraint applies during inner selection. Thresholds can transfer
imperfectly to refitted models and new subjects. The 70% floor and equal
weighting were chosen for this follow-up.

The CSVs hold aggregate fold and repeat metrics, selected settings, inner
curves and paired differences against pooled tuning. The corrected 95%
intervals are approximate, fold-level, and unadjusted for multiple comparisons.
Differences in pooled AUC are averaged across repeats. Pooled and fold-mean
differences can diverge because pooled AUC compares scores from multiple
fits. The outer cohort is reused from the previous investigation.

## Frozen refit

From the repository root:

```sh
.venv/bin/python -m pip install openpyxl==3.1.5
MPLBACKEND=Agg .venv/bin/python experiments/ridge_nyu/final_fit.py
```

This refits all-edge ridge at fixed λ = 10 on the 269 labeled subjects
and scores the 117 unlabeled subjects at a cutoff of 0.5. It uses the
same preprocessing and logistic objective as the CV run. The metadata
records input checksums and software versions. The script fills only the
prediction columns in a local, Git-ignored copy of the bundled initial
template. Supply `--template PATH` to verify and fill a different template
with the same test IDs and column layout. Use the template specified for
the applicable round.

Report the fixed model's **exploratory** repeated-CV AUC as 0.784 overall
and 0.729 at NYU, with NYU sensitivity of 50.8% at the 0.5 cutoff.
The historical 0.786 Round 1 hidden-test AUC belongs to the previous fit.
The frozen refit has no independent AUC measurement.

## Original diagnosis-only folds

With R and `rsample` 1.3.2 available, rerun from the repository root:

```sh
MPLBACKEND=Agg .venv/bin/python experiments/ridge_nyu/check_original_folds.py
```

This reconstructs split A with the original R validation helper and
seed 6000, and split B with the original per-class shuffle and seed 2026.
These are the two splits behind the 0.767 tuned all-edge baseline in
`experiments/summary.csv`. The historical baseline searched both alpha
and lambda. Its scores come from the saved summary. The check evaluates
fixed ridge λ = 10 using the frozen model's preprocessing and solver.
It also reruns fixed lasso on split A as a cross-check. The Python lasso
objective yielded 0.740969 AUC, close to the archived R workflow's
0.741190. The local R runtime was 4.5.0 with rsample 1.3.2.

| Original split | Historical tuned AUC | Fixed λ = 10 AUC | Difference | Fixed λ = 10 NYU AUC |
| --- | ---: | ---: | ---: | ---: |
| A, seed 6000 | 0.7667 | 0.7785 | +0.0119 | 0.7100 |
| B, seed 2026 | 0.7675 | 0.7967 | +0.0292 | 0.7516 |
| Mean | 0.7671 | 0.7876 | +0.0205 | 0.7308 |

The same-fold improvement is exploratory because λ = 10 was selected
using the same labeled cohort. Split-specific and fold-level results are
in `original_split_metrics.csv` and `original_fold_metrics.csv`.
