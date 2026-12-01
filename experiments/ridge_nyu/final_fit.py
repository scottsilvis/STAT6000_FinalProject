"""Refit the frozen ridge model and fill a local copy of a matching template."""
import argparse
import hashlib
import json
import platform
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np
from openpyxl import load_workbook
from scipy.io import loadmat

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(OUT.parent / "site_repeated_pca"))
from run import DATA, preprocess, principal_scores, ridge_score, threadpool_limits

PENALTY = 10.0
CUTOFF = 0.5
HEADERS = ("subject_id", "site", "predicted_label", "predicted_probability")


def subject_key(value):
    return str(value).strip().zfill(7)


def fill_template(template, predictions, destination):
    workbook = load_workbook(template)
    sheet = workbook["Test Predictions"]
    if tuple(cell.value for cell in sheet[1]) != HEADERS:
        raise ValueError("Unexpected template column headers")
    rows = list(sheet.iter_rows(min_row=2, max_col=4))
    keys = [subject_key(row[0].value) for row in rows]
    if len(keys) != len(predictions) or set(keys) != predictions.keys():
        raise ValueError("Template must contain exactly one row per test subject")
    original = []
    for key, (subject, site, label, probability) in zip(keys, rows):
        expected_site, score = predictions[key]
        if site.value != expected_site:
            raise ValueError("Template site disagrees with MAT file")
        original.append((subject.value, site.value))
        label.value = int(score >= CUTOFF)
        probability.value = float(score)

    temporary = destination.with_suffix(".tmp.xlsx")
    try:
        workbook.save(temporary)
        checked = load_workbook(temporary, read_only=True)
        try:
            saved = list(checked["Test Predictions"].values)
            if saved[0] != HEADERS or len(saved) != len(rows) + 1:
                raise ValueError("Saved workbook dimensions or headers changed")
            for key, pair, row in zip(keys, original, saved[1:]):
                score = predictions[key][1]
                if (row[:2] != pair or row[2] != int(score >= CUTOFF)
                        or not np.isclose(row[3], score, rtol=0, atol=1e-15)):
                    raise ValueError("Saved workbook verification failed")
        finally:
            checked.close()
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
        workbook.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path,
                        default=ROOT / "ABIDE_Initial_Test_Predictions_Template.xlsx")
    args = parser.parse_args()
    destination = OUT / "frozen_ridge_test_predictions.xlsx"
    if args.template.resolve() == destination:
        parser.error("Choose a separate input template")

    fields = ["is_train", "FC_edges", "label_ASD_train_only", "site", "subject_id"]
    study = loadmat(DATA, variable_names=fields, simplify_cells=True)
    train = study["is_train"] == 1
    y = study["label_ASD_train_only"][train]
    edges = study["FC_edges"].T
    ids = study["subject_id"]
    if edges.shape != (386, 19900) or len(y) != 269 or set(y) != {0, 1} or len(set(ids)) != 386:
        raise ValueError("Unexpected dimensions, training labels, or duplicate IDs")

    with threadpool_limits(limits=2, user_api="blas"):
        analysis, assessment = preprocess(edges[train].astype(float), edges[~train].astype(float))
        train_scores, test_scores = principal_scores(analysis, assessment)
        probabilities = ridge_score(train_scores, y, test_scores, PENALTY)
    if len(probabilities) != 117 or not np.all((probabilities >= 0) & (probabilities <= 1)):
        raise ValueError("Expected 117 valid ASD probabilities")

    predictions = {subject_key(subject): (site, score) for subject, site, score in
                   zip(ids[~train], study["site"][~train], probabilities)}
    fill_template(args.template, predictions, destination)
    metadata = {
        "model": "L2-penalized logistic regression",
        "lambda": PENALTY,
        "classification_cutoff": CUTOFF,
        "training_subjects": len(y),
        "predictors_before_filtering": edges.shape[1],
        "predictors_after_filtering": analysis.shape[1],
        "verified_template_rows": len(predictions),
        "input_sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(),
        "template_sha256": hashlib.sha256(args.template.read_bytes()).hexdigest(),
        "python": platform.python_version(),
        "dependencies": {name: version(name) for name in (
            "numpy", "scipy", "scikit-learn", "pandas", "matplotlib", "threadpoolctl", "openpyxl"
        )},
    }
    (OUT / "final_fit_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Fit on {len(y)} labeled subjects. Verified {len(predictions)} rows in {destination}.")


if __name__ == "__main__":
    main()
