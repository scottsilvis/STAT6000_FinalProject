"""Ridge-only follow-up on the same labeled subjects and outer folds."""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import t
from sklearn.metrics import roc_curve

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent / "site_repeated_pca"))
from run import (LAMBDAS, METRICS, OUTER_SEEDS, StratifiedKFold, metrics,
                 preprocess, principal_scores, ridge_score, threadpool_limits,
                 training_data)

BASE = "Pooled tuning"
CUTOFF = "NYU cutoff"
FIXED = "Fixed λ = 10"
ONE_SE = "One-SE tuning"
NYU = "NYU-weighted tuning"
METHODS = (BASE, FIXED, ONE_SE, NYU, CUTOFF)


def evaluate(y, score, threshold):
    result = metrics(y, score)
    predicted = score >= threshold
    result[1:] = [(predicted == y).mean(), predicted[y == 1].mean(),
                  (~predicted[y == 0]).mean()]
    return result


def inner_scores(x, y, site, strata, train, seed):
    scores = np.empty((len(train), len(LAMBDAS)))
    pooled, nyu = [], []
    splits = StratifiedKFold(5, shuffle=True, random_state=seed)
    for analysis, validation in splits.split(x[train], strata[train]):
        tr, va = train[analysis], train[validation]
        a, b = principal_scores(*preprocess(x[tr], x[va]))
        score = np.column_stack([ridge_score(a, y[tr], b, v) for v in LAMBDAS])
        scores[validation] = score
        mask = site[va] == "NYU"
        pooled.append([metrics(y[va], s)[0] for s in score.T])
        nyu.append([metrics(y[va][mask], s[mask])[0] for s in score.T])
    return scores, np.array(pooled), np.array(nyu)


def nyu_cutoff(y, score):
    fpr, tpr, thresholds = roc_curve(y, score, drop_intermediate=False)
    eligible = np.flatnonzero((fpr <= 0.30) & np.isfinite(thresholds))
    if not len(eligible):
        return 1.0
    # Maximize Youden J at specificity >= 70%; descending cutoffs break ties.
    return thresholds[eligible[np.argmax((tpr - fpr)[eligible])]]


def aggregate(predictions, by_fold):
    keys = ["repeat", "fold", "rule"] if by_fold else ["repeat", "rule"]
    records = []
    for key, frame in predictions.groupby(keys, sort=False):
        for group, subset in (("Overall", frame), ("NYU", frame[frame.nyu])):
            values = evaluate(subset.y.to_numpy(), subset.score.to_numpy(),
                              subset.threshold.to_numpy())
            records.append((*key, group, len(subset), *values))
    return pd.DataFrame(records, columns=[*keys, "group", "n", *METRICS])


def report(predictions, settings, curves):
    repeats = aggregate(predictions, by_fold=False)
    folds = aggregate(predictions, by_fold=True)
    repeats.to_csv(OUT / "repeat_metrics.csv", index=False)
    folds.to_csv(OUT / "fold_metrics.csv", index=False)
    settings.to_csv(OUT / "selected_settings.csv", index=False)
    curves.to_csv(OUT / "inner_curves.csv", index=False)
    comparisons = []
    for group, part in folds.groupby("group"):
        group_n = repeats.loc[repeats.group.eq(group), "n"].iloc[0]
        ratio = (part.n / (group_n - part.n)).mean()
        pooled = repeats[repeats.group == group]
        for metric in METRICS:
            by_fold = part.pivot(index=["repeat", "fold"], columns="rule", values=metric)
            by_repeat = pooled.pivot(index="repeat", columns="rule", values=metric)
            for rule in METHODS[1:]:
                delta = by_fold[rule] - by_fold[BASE]
                repeated = by_repeat[rule] - by_repeat[BASE]
                half = t.ppf(.975, len(delta) - 1) * delta.std() * np.sqrt(1 / len(delta) + ratio)
                comparisons.append((group, rule, metric, repeated.mean(), repeated.min(),
                                    repeated.max(), delta.mean(), delta.mean() - half,
                                    delta.mean() + half, (repeated > 0).sum()))
    pd.DataFrame(comparisons, columns=["group", "rule", "metric", "mean_repeat_delta",
                 "min_repeat_delta", "max_repeat_delta", "mean_fold_delta", "corrected_low",
                 "corrected_high", "repeats_improved"]).to_csv(OUT / "paired_deltas.csv", index=False)

    plt.style.use("seaborn-v0_8-whitegrid")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    mean = curves.groupby("lambda")[["pooled_auc", "nyu_auc"]].mean()
    axes[0].semilogx(mean.index, mean.pooled_auc, "o-", label="Overall")
    axes[0].semilogx(mean.index, mean.nyu_auc, "o-", label="NYU")
    axes[0].axvline(10, color="grey", linestyle="--", linewidth=1)
    axes[0].set(xlabel="Ridge λ", ylabel="Mean inner-fold AUC")
    axes[0].legend()
    for rule in METHODS[:-1]:
        data = repeats[(repeats.rule == rule) & (repeats.group == "NYU")]
        axes[1].plot(data.repeat, data.auc, "o-", label=rule)
    axes[1].set(xlabel="Outer repeat", ylabel="Held-out NYU ROC AUC", xticks=range(1, 6))
    axes[1].legend(fontsize=8)
    fig.savefig(OUT / "ridge_nyu.png", dpi=180)
    plt.close(fig)


def main():
    x, y, site = training_data()
    strata = np.char.add(site.astype(str), y.astype(str))
    predictions, settings, curves = [], [], []
    for repeat, seed in enumerate(OUTER_SEEDS, 1):
        splitter = StratifiedKFold(5, shuffle=True, random_state=seed)
        for fold, (tr, va) in enumerate(splitter.split(x, strata), 1):
            inner, overall, nyu = inner_scores(x, y, site, strata, tr, seed * 10 + fold)
            means = overall.mean(axis=0)
            nyu_means = nyu.mean(axis=0)
            best = len(LAMBDAS) - 1 - np.argmax(means[::-1])
            weighted = (means + nyu_means) / 2
            best_nyu = len(LAMBDAS) - 1 - np.argmax(weighted[::-1])
            one_se = overall[:, best].std(ddof=1) / np.sqrt(len(overall))
            strongest = np.flatnonzero(means >= means[best] - one_se)[-1]
            mask = site[tr] == "NYU"
            cutoff = nyu_cutoff(y[tr][mask], inner[:, best][mask])
            candidates = {BASE: best, FIXED: np.flatnonzero(LAMBDAS == 10)[0],
                          ONE_SE: strongest, NYU: best_nyu, CUTOFF: best}
            a, b = principal_scores(*preprocess(x[tr], x[va]))
            scores = {j: ridge_score(a, y[tr], b, LAMBDAS[j])
                      for j in sorted(set(candidates.values()))}
            for rule, index in candidates.items():
                threshold = cutoff if rule == CUTOFF else 0.5
                predictions.append(pd.DataFrame({
                    "repeat": repeat, "fold": fold, "rule": rule,
                    "nyu": site[va] == "NYU", "y": y[va], "score": scores[index],
                    "threshold": np.where(site[va] == "NYU", threshold, 0.5),
                }))
                settings.append((repeat, fold, rule, LAMBDAS[index], threshold))
            for j, penalty in enumerate(LAMBDAS):
                curves.append((repeat, fold, penalty, means[j], nyu_means[j]))
        print(f"Finished outer repeat {repeat}", flush=True)
    report(pd.concat(predictions),
           pd.DataFrame(settings, columns=["repeat", "fold", "rule", "lambda", "nyu_cutoff"]),
           pd.DataFrame(curves, columns=["repeat", "fold", "lambda", "pooled_auc", "nyu_auc"]))


if __name__ == "__main__":
    with threadpool_limits(limits=2, user_api="blas"):
        main()
