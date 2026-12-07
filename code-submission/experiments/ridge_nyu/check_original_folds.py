"""Evaluate frozen ridge on the historical A and B diagnosis-only splits."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(OUT.parent / "site_repeated_pca"))
from run import (METRICS, fixed_lasso, metrics, preprocess, principal_scores,
                 ridge_score, threadpool_limits, training_data)

PENALTY = 10.0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rscript", default="Rscript")
    args = parser.parse_args()
    x, y, sites = training_data()
    with TemporaryDirectory(prefix="stat6000-folds-") as folder:
        labels, assignments = (Path(folder) / name for name in ("labels.csv", "folds.csv"))
        pd.DataFrame({"diagnosis": y}).to_csv(labels, index=False)
        subprocess.run([args.rscript, "--vanilla", str(OUT / "original_folds.R"),
                        str(labels), str(assignments)], cwd=ROOT, check=True)
        splits = pd.read_csv(assignments)

    history = pd.read_csv(OUT.parent / "summary.csv").set_index("variant").loc["baseline_raw"]
    pooled_rows, fold_rows = [], []
    with threadpool_limits(limits=2, user_api="blas"):
        for name, membership in splits.items():
            assert len(membership) == len(y) and set(membership) == set(range(1, 6))
            oof = np.full(len(y), np.nan)
            lasso = np.full(len(y), np.nan)
            for fold in range(1, 6):
                held_out = membership.to_numpy() == fold
                a, b = preprocess(x[~held_out], x[held_out])
                za, zb = principal_scores(a, b)
                oof[held_out] = ridge_score(za, y[~held_out], zb, PENALTY)
                fold_rows.append((name, fold, int(held_out.sum()),
                                  *metrics(y[held_out], oof[held_out])))
                if name == "A":
                    lasso[held_out] = fixed_lasso(a, y[~held_out], b)

            if name == "A":
                original = pd.read_csv(ROOT / "results" / "model_comparison.csv")
                historical_lasso = original.set_index("model").loc["Logistic regression", "roc_auc"]
                print(f"Split A lasso check: {metrics(y, lasso)[0]:.6f} "
                      f"(repository R workflow {historical_lasso:.6f})")
            for group, mask in (("Overall", np.ones(len(y), dtype=bool)), ("NYU", sites == "NYU")):
                values = metrics(y[mask], oof[mask])
                historical = history[f"AUC_{name}"] if group == "Overall" else None
                pooled_rows.append((name, group, int(mask.sum()), *values, historical,
                                    values[0] - historical if historical is not None else None))

    pooled = pd.DataFrame(pooled_rows, columns=["split", "group", "n", *METRICS,
                                               "historical_tuned_auc", "auc_difference"])
    pooled.to_csv(OUT / "original_split_metrics.csv", index=False)
    pd.DataFrame(fold_rows, columns=["split", "fold", "n", *METRICS]).to_csv(
        OUT / "original_fold_metrics.csv", index=False)
    print(pooled.to_string(index=False))


if __name__ == "__main__":
    main()
