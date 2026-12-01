# STAT 6000 — ABIDE I Classification Project

This course project compares methods for distinguishing autism spectrum disorder (ASD) from controls using resting-state functional connectivity. The dataset contains 386 participants from NYU, UM_1, and USM: 269 labeled training subjects and 117 hidden-test subjects, with 19,900 connectivity edges per subject.

## Frozen ridge model

The current prediction workflow uses ridge logistic regression with a fixed
penalty of **λ = 10** and all 19,900 connectivity edges. It fits preprocessing
and the model on the 269 labeled subjects, then generates ASD probabilities and
labels at a 0.5 cutoff for the 117 hidden-test subjects.

From the repository root, use Python 3.12:

```bash
python -m venv .venv
.venv/bin/python -m pip install -r experiments/site_repeated_pca/requirements.txt openpyxl==3.1.5
MPLBACKEND=Agg .venv/bin/python experiments/ridge_nyu/final_fit.py
```

The script fills a copy of the bundled initial-round template, verifies all
117 subject IDs and sites, and saves
`experiments/ridge_nyu/frozen_ridge_test_predictions.xlsx` locally. Git ignores
the workbook. Use `--template PATH` if the course provides a template for a
different round. The [fit metadata](experiments/ridge_nyu/final_fit_metadata.json)
records the model settings, inputs, and package versions.

### Validation results

| Evaluation | Comparison model ROC AUC | Fixed λ = 10 ROC AUC |
| --- | ---: | ---: |
| Five repeated site-and-diagnosis-stratified five-fold splits | 0.770 (ridge tuned within each fold) | 0.784 |
| NYU subjects on the same repeated splits | 0.709 (ridge tuned within each fold) | 0.729 |
| Two earlier diagnosis-stratified splits, mean | 0.7671 (historical tuned all-edge model) | 0.7876 |

The choice of λ = 10 was informed by this same labeled cohort, so these
comparisons are exploratory. NYU sensitivity was 50.8% at the 0.5 cutoff.
The Round 1 ridge fit used λ ≈ 15.4 and scored **0.786 ROC AUC on the hidden
test set**. The frozen λ = 10 model is awaiting an independent test score.

See the [ridge follow-up](experiments/ridge_nyu/README.md) for reproducibility
instructions and the original-fold rerun, and the
[repeated-CV findings](experiments/site_repeated_pca/FINDINGS.md) for the
site metrics and PCA + LDA comparison.

## Run the original R analysis

Install the packages once.

```r
install.packages(c("R.matlab", "pROC", "tidymodels", "discrim", "kknn", "glmnet", "ggplot2", "here"))
```

The instructor-provided files are in [`data/`](data/):

- `data/ABIDEI_Final_Project.mat`
- `data/ABIDEI_three_sites_behavior.csv`

From the repository root, run the original EDA and model comparison.

```r
source("run_analysis.R")
```

or

```bash
Rscript run_analysis.R
```

The script loads the data, runs the EDA, cross-validates three models, picks the model with the highest pooled held-out ROC AUC, and predicts the 117 test subjects. All outputs are written to `results/`. Results from the last run are already in `results/`, so teammates can read them without rerunning anything.

## What each file does

[`run_analysis.R`](run_analysis.R) sources these scripts in order.

| File | Role |
| --- | --- |
| `R/metrics.R` | `measure()` returns ROC AUC, accuracy, sensitivity, specificity, and confusion counts |
| `R/01_load_data.R` | Loads connectivity data and demographics, splits training and test subjects, and checks the data |
| `R/02_eda.R` | EDA tables and four figures |
| `R/03_validation.R` | Five diagnosis-stratified folds (seed 6000) and per-fold scoring of a workflow |
| `R/04_logistic-regression.R` | Regularized logistic regression workflow |
| `R/04_pca.R` | PCA + LDA and PCA + KNN workflows |
| `R/05_compare.R` | Scores every model on the same folds and ranks them by ROC AUC |
| `R/06_predict.R` | Refits the best model on all labeled subjects and predicts the test subjects |
| `R/utils_plot.R` | `save_fig()` and `save_table()` helpers |

## Original R methods and validation

All models use the same five diagnosis-stratified folds. Each model's recipe learns imputation, filtering, scaling, and PCA from the **training portion of each fold only**, never from validation or test subjects.

- **Logistic regression:** `glmnet` engine, fixed L1 penalty of 0.01, on all 19,900 standardized edges. Regularization makes this feasible with far more edges than subjects.
- **PCA + LDA:** `MASS` engine on 10 principal components.
- **PCA + KNN:** `kknn` engine on 10 principal components, 7 neighbors.

The settings are fixed and were not tuned. The best model is chosen automatically by pooled out-of-fold ROC AUC, using training subjects only. That AUC is not an independent performance estimate, because the same folds were used to choose the model. See [RESULTS.md](RESULTS.md) for the numbers.

## Original R outputs

| File | Contents |
| --- | --- |
| `site_counts.csv`, `class_balance.csv`, `sex_counts.csv`, `age_summary.csv`, `feature_summary.csv` | EDA tables |
| `site_counts.png`, `class_balance.png`, `age_distribution.png`, `sex_codes.png` | EDA figures |
| `fold_metrics.csv` | One row per held-out fold and model |
| `model_comparison.csv` | Pooled out-of-fold metrics and confusion counts |
| `session_info.txt` | R and package versions |
| `test_predictions.csv` | Test-subject predictions. Created locally and ignored by Git |

Sex is stored as codes 1 and 2. The supplied files do not say what the codes mean, so the EDA leaves them as codes.

Keep subject-level predictions local. Hidden labels must stay outside development and must never be reconstructed from external data.

## Round 1 reference

Round 1 used the tuned ridge fit from
[`experiments/tune_check_and_fit.R`](experiments/tune_check_and_fit.R).
The [official Round 1 Excel template](https://auburn.instructure.com/courses/1739715/files/295332460?wrap=1)
required one row per test subject in template order, with ASD coded as 1,
control as 0, and a probability between 0 and 1. The course ranks
submissions by test ROC AUC, with accuracy as the tiebreaker.

The original assignment lists December 6 for final materials. Follow the course policy for acknowledging assistance.
