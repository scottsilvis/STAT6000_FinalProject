# Site performance and repeated nested cross-validation

From the repository root, using Python 3.12:

```sh
python -m venv .venv
.venv/bin/python -m pip install -r experiments/site_repeated_pca/requirements.txt
MPLBACKEND=Agg .venv/bin/python experiments/site_repeated_pca/run.py
```

The script reads the bundled MAT file, subsets to the 269 rows marked as
training, and writes aggregate results and PNG figures beside the script.
It records the input checksum, outer seeds, and package versions in
`run_metadata.json`. Subject-level scores stay in memory.

## Design

- Five independently shuffled five-fold partitions use seeds 6000–6004 and
  stratify on site × diagnosis. Each of the 25 outer training sets gets its
  own five-fold stratified inner CV, using seed `outer_seed * 10 + fold`.
  All models use identical outer folds. Site is used for stratification and
  reporting. Connectivity edges are the sole predictors.
- Every inner and outer fit learns its own median imputation, zero-variance
  filter, and scaling from its analysis rows. PCA is recalculated in each
  analysis set using the eigendecomposition of the centered subject Gram
  matrix. Validation and assessment scores use the fitted transform.
- The fixed lasso reproduces the original glmnet binomial L1 objective on
  standardized edges at λ = 0.01, with an unpenalized intercept, using a
  SciPy solver checked against the objective's first-order optimality
  conditions. The Python splits and optimizer can differ from the original
  R workflow. Ridge logistic regression uses glmnet's λ convention and
  all nonzero singular directions, which preserves the full edge-space L2
  objective. The ridge grid has 13 log-spaced λ values from 0.001 to 1000.
- PCA + LDA uses empirical class priors and evaluates 40, 80, 120 and
  160 components. Inner mean fold AUC determines both tuned settings.
  Exact ties favor larger λ or fewer components. Each selected setting
  is refit using the full outer analysis set before outer scoring. A
  separate descriptive table gives outer fold results for each fixed k.
- ASD is positive. Accuracy, sensitivity and specificity use an ASD
  probability cutoff of 0.5. Pooled metrics are calculated once per repeat
  from one held-out prediction per subject, overall and within each site.
  Site estimates reflect performance on held-out subjects from sites
  represented in model training.
- Repeat ranges describe sensitivity to the partition. Paired comparisons
  use an approximate 95% corrected resampled t interval for the mean
  *fold-level* difference, with variance multiplier
  `1/25 + mean(assessment size / analysis size)`. This accounts
  approximately for fold overlap. Site intervals use 1,000 bootstrap draws
  resampling subjects within site and diagnosis, using the same draw for
  all repeats and models. They are conditional on the fitted out-of-fold
  predictions and observed site class balance, and omit model-refit
  uncertainty. Intervals are descriptive and unadjusted for multiplicity.

## Outputs

| File | Contents |
| --- | --- |
| `fold_metrics.csv` | Outer metrics for the baseline and both tuned procedures |
| `repeat_metrics.csv`, `model_summary.csv` | Pooled metrics by repeat and their mean, SD and range |
| `paired_comparisons.csv` | Paired differences against fixed lasso, corrected intervals and fold wins |
| `inner_cv.csv` | Every inner-fold candidate AUC and selection flags |
| `pca_fixed_fold_metrics.csv` | Outer metrics for each prespecified fixed component count |
| `site_metrics.csv` | Site and model estimates, class sizes, repeat ranges and bootstrap intervals |
| `repeated_cv.png`, `site_performance.png` | Repeat, tuning and site figures |
| `FINDINGS.md` | Results, review of earlier experiments and recommendations |
