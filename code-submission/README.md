# STAT 6000 Group 1: Reproducible code

Run every command from the extracted submission folder (the folder containing this README and `run_analysis.R`). Do not run from the parent Git repository.

## Inputs supplied by the course

Create a `data/` folder beside this README. Place the following course-provided files in it without renaming them:

- `data/ABIDEI_Final_Project.mat` (required by both the analysis and final prediction pathways).
- `data/ABIDEI_three_sites_behavior.csv` (required by the R analysis for demographics).

Keep the official blank prediction template separate and pass its path using `--template`. Neither the data nor the finished prediction workbook is bundled here. `experiments/summary.csv` contains aggregate historical comparison results, not subject-level inputs; the historical fold check uses it as a reference.

## Final prediction: fixed ridge (lambda = 10)

Use Python 3.12 (the recorded refit used 3.12.14). In a virtual environment, install the pinned requirements:

```sh
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r experiments/site_repeated_pca/requirements.txt openpyxl==3.1.5
$env:MPLBACKEND = 'Agg'
.\.venv\Scripts\python.exe experiments/ridge_nyu/final_fit.py --template "C:/path/to/official_blank_template.xlsx"
```

macOS or Linux:

```sh
.venv/bin/python -m pip install -r experiments/site_repeated_pca/requirements.txt openpyxl==3.1.5
MPLBACKEND=Agg .venv/bin/python experiments/ridge_nyu/final_fit.py --template "/path/to/official_blank_template.xlsx"
```

The script trains on the 269 labeled subjects and fills the required 117 rows in a copy of the template. It verifies the IDs, sites and saved predictions, and writes `experiments/ridge_nyu/frozen_ridge_test_predictions.xlsx` and `experiments/ridge_nyu/final_fit_metadata.json`. Use only the course-specified template. The original file remains unchanged.

## Report results

Install the R packages in an R session (historical fold checks were recorded using R 4.5.0 and rsample 1.3.2):

```r
install.packages(c("R.matlab", "pROC", "tidymodels", "discrim", "kknn",
                   "glmnet", "ggplot2", "here"))
```

| Command from the submission folder | Produces |
| --- | --- |
| `Rscript run_analysis.R` | EDA figures and summaries, original five-fold LASSO/PCA model comparison (Table 1), and a **baseline** test CSV. The baseline CSV is not the final workbook. |
| `python experiments/site_repeated_pca/run.py` | Repeated site-by-diagnosis CV, tuned ridge and PCA + LDA comparisons, and within-site metrics. |
| `python experiments/ridge_nyu/run.py` | Fixed-vs-tuned ridge and NYU follow-up on the same repeated splits. |
| `Rscript experiments/tune_check_and_fit.R` | Historical Round 1 tuning and test probabilities. Run the original R analysis first; this reads its baseline CSV. |
| `python experiments/ridge_nyu/check_original_folds.py` | Historical same-fold comparison; optional if only rerunning the main repeated CV. Run the original R analysis first. Requires `Rscript` on PATH and `rsample`. |

For the Python commands in the table, use the virtual environment's interpreter shown above. Set `MPLBACKEND=Agg` when running without a graphical display. The fixed lambda comparison uses the same labeled cohort that informed the fixed setting, so it is exploratory. Hidden-test leaderboard scores cannot be recomputed without the held-out labels.

Package only this code folder as the code ZIP. If you rerun the workflows, omit `data/`, `.venv/`, generated results and any prediction worksheets or CSVs from the ZIP. The report PDF and completed prediction workbook are separate submission files.
