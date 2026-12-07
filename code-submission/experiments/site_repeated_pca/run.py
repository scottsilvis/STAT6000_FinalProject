"""Training-only nested CV. Run from the repository root using the README."""
import hashlib
import json
import platform
from importlib.metadata import version
from pathlib import Path
import warnings

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.io import loadmat
from scipy.linalg import eigh
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import t
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from threadpoolctl import threadpool_limits

OUT = Path(__file__).resolve().parent
DATA = OUT.parents[1] / "data" / "ABIDEI_Final_Project.mat"
OUTER_SEEDS = (6000, 6001, 6002, 6003, 6004)
LAMBDAS = np.logspace(-3, 3, 13)
COMPONENTS = (40, 80, 120, 160)
SITES = ("NYU", "UM_1", "USM")
METRICS = ("auc", "accuracy", "sensitivity", "specificity")
LASSO = "Fixed lasso"
RIDGE = "Tuned ridge"
PCA = "Tuned PCA + LDA"


def training_data():
    fields = ["is_train", "FC_edges", "label_ASD_train_only", "site", "subject_id"]
    study = loadmat(DATA, variable_names=fields, simplify_cells=True)
    train = study["is_train"] == 1
    x = np.ascontiguousarray(study["FC_edges"][:, train].T, dtype=np.float64)
    y = study["label_ASD_train_only"][train]
    site = study["site"][train]
    ids = study["subject_id"][train]
    assert x.shape == (269, 19900) and set(y) == {0, 1}
    assert set(site) == set(SITES) and len(set(ids)) == len(ids)
    return x, y, site


def preprocess(train, assessment):
    # glmnet rescales predictors to population variance one. For PCA,
    # sample-variance scaling differs only by a common multiplier.
    if not np.isfinite(train).all() or not np.isfinite(assessment).all():
        train = np.where(np.isfinite(train), train, np.nan)
        assessment = np.where(np.isfinite(assessment), assessment, np.nan)
        observed = np.isfinite(train).any(axis=0)
        train, assessment = train[:, observed], assessment[:, observed]
        medians = np.nanmedian(train, axis=0)
        train = np.where(np.isfinite(train), train, medians)
        assessment = np.where(np.isfinite(assessment), assessment, medians)
    keep = np.ptp(train, axis=0) > 0
    train, assessment = train[:, keep], assessment[:, keep]
    center, scale = train.mean(axis=0), train.std(axis=0)
    return (np.ascontiguousarray((train - center) / scale),
            np.ascontiguousarray((assessment - center) / scale))


def principal_scores(train, assessment):
    # Exact subject-space PCA. The full nonzero basis preserves the L2
    # penalty and all linear training scores for the ridge fit.
    values, vectors = eigh(train @ train.T)
    keep = values > values[-1] * len(train) * np.finfo(float).eps
    roots = np.sqrt(values[keep][::-1])
    vectors = vectors[:, keep][:, ::-1]
    assert len(roots) >= max(COMPONENTS)
    return vectors * roots, ((assessment @ train.T) @ vectors) / roots


def fixed_lasso(train, y, assessment):
    """Solve glmnet's binomial L1 objective and check all features for KKT violations."""
    penalty = 0.01
    intercept = logit(y.mean())
    active = np.empty(0, dtype=int)
    coefficients = np.empty(0)
    residual = expit(intercept) - y

    for _ in range(100):
        gradient = (train.T @ residual) / len(y)
        violating = np.flatnonzero(np.abs(gradient) > penalty + 2e-7)
        new = np.setdiff1d(violating, active)
        if not len(new):
            nonzero = coefficients != 0
            error = gradient[active[nonzero]] + penalty * np.sign(coefficients[nonzero])
            assert np.max(np.abs(error), initial=0) <= 2e-7
            assert np.abs(residual.mean()) <= 2e-7
            assert np.max(np.abs(gradient[active[~nonzero]]), initial=0) <= penalty + 2e-7
            return expit(assessment[:, active] @ coefficients + intercept)

        # Add the largest violations and optimize on this working set. Two
        # nonnegative variables encode each unrestricted L1 coefficient.
        added = new[np.argsort(np.abs(gradient[new]))[-128:]]
        active = np.concatenate([active, added])
        coefficients = np.pad(coefficients, (0, len(added)))
        x = np.ascontiguousarray(train[:, active])
        p = len(active)

        def objective(params):
            beta = params[1:p + 1] - params[p + 1:]
            eta = x @ beta + params[0]
            loss = np.mean(np.logaddexp(0, eta) - y * eta)
            residual = expit(eta) - y
            gradient = (x.T @ residual) / len(y)
            return (loss + penalty * params[1:].sum(),
                    np.r_[residual.mean(), penalty + gradient, penalty - gradient])

        initial = np.r_[intercept, coefficients.clip(min=0), (-coefficients).clip(min=0)]
        result = minimize(
            objective, initial, jac=True, method="L-BFGS-B",
            bounds=[(None, None)] + [(0, None)] * (2 * p),
            options={"ftol": 1e-15, "gtol": 1e-9, "maxiter": 3000},
        )
        if not result.success:
            raise RuntimeError(result.message)
        intercept = result.x[0]
        coefficients = result.x[1:p + 1] - result.x[p + 1:]
        residual = expit(x @ coefficients + intercept) - y
    raise RuntimeError("Lasso working set did not converge")


def ridge_score(train, y, assessment, penalty):
    # sklearn minimizes summed loss plus penalty/C. glmnet uses mean loss
    # plus lambda times penalty, with an unpenalized intercept in both.
    model = LogisticRegression(C=1 / (len(y) * penalty), solver="lbfgs",
                               max_iter=6000, tol=1e-9)
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        model.fit(train, y)
    return model.predict_proba(assessment)[:, 1]


def lda(train, y, assessment, k):
    assert k <= len(y) - 2
    fit = LinearDiscriminantAnalysis(solver="svd").fit(train[:, :k], y)
    return fit.predict_proba(assessment[:, :k])[:, 1]


def metrics(y, score):
    positive = score >= 0.5
    return np.array([roc_auc_score(y, score), np.mean(positive == y),
                     positive[y == 1].mean(), (~positive[y == 0]).mean()])


def tune(x, y, outer_train, strata, seed, repeat, fold):
    rows = []
    splits = StratifiedKFold(5, shuffle=True, random_state=seed)
    for inner_fold, (analysis, validation) in enumerate(
        splits.split(x[outer_train], strata[outer_train]), 1
    ):
        tr, va = outer_train[analysis], outer_train[validation]
        a, b = principal_scores(*preprocess(x[tr], x[va]))
        for model, settings in ((RIDGE, LAMBDAS), (PCA, COMPONENTS)):
            for setting in settings:
                if model == RIDGE:
                    score = ridge_score(a, y[tr], b, setting)
                else:
                    score = lda(a, y[tr], b, setting)
                rows.append((repeat, fold, inner_fold, model, setting,
                             roc_auc_score(y[va], score)))
    results = pd.DataFrame(rows, columns=[
        "repeat", "fold", "inner_fold", "model", "setting", "auc",
    ])
    means = results.groupby(["model", "setting"]).auc.mean()
    ridge = means[RIDGE].sort_index(ascending=False).idxmax()
    k = int(means[PCA].idxmax())
    results["selected"] = (
        (results.model.eq(RIDGE) & results.setting.eq(ridge))
        | (results.model.eq(PCA) & results.setting.eq(k))
    )
    return ridge, k, results


def summarize(predictions, tuning):
    folds = []
    repeats = []
    for (repeat, model), group in predictions.groupby(["repeat", "model"]):
        assert sorted(group.row) == list(range(len(group))) and len(group) == 269
        repeats.append((repeat, model, *metrics(group.y.to_numpy(), group.score.to_numpy())))
        for fold, part in group.groupby("fold"):
            folds.append((repeat, fold, model, len(part), *metrics(part.y.to_numpy(), part.score.to_numpy())))
    folds = pd.DataFrame(folds, columns=["repeat", "fold", "model", "n", *METRICS])
    repeats = pd.DataFrame(repeats, columns=["repeat", "model", *METRICS])
    folds.to_csv(OUT / "fold_metrics.csv", index=False)
    repeats.to_csv(OUT / "repeat_metrics.csv", index=False)
    repeats.groupby("model")[list(METRICS)].agg(["mean", "std", "min", "max"]).to_csv(OUT / "model_summary.csv")
    tuning.to_csv(OUT / "inner_cv.csv", index=False)

    # Approximate corrected resampled t intervals for paired fold differences.
    ratio = (folds.n / (269 - folds.n)).mean()
    comparisons = []
    for metric in METRICS:
        wide = folds.pivot(index=["repeat", "fold"], columns="model", values=metric)
        pooled = repeats.pivot(index="repeat", columns="model", values=metric)
        for model in (RIDGE, PCA):
            diff = wide[model] - wide[LASSO]
            half = t.ppf(0.975, len(diff) - 1) * diff.std() * np.sqrt(1 / len(diff) + ratio)
            pooled_diff = pooled[model] - pooled[LASSO]
            comparisons.append((model, metric, pooled_diff.mean(), pooled_diff.min(),
                                pooled_diff.max(), diff.mean(), diff.mean() - half,
                                diff.mean() + half, int((diff > 0).sum())))
    pd.DataFrame(comparisons, columns=[
        "model", "metric", "mean_pooled_difference", "min_pooled_difference",
        "max_pooled_difference", "mean_fold_difference", "corrected_low",
        "corrected_high", "fold_wins",
    ]).to_csv(OUT / "paired_comparisons.csv", index=False)
    return repeats


def site_summary(predictions):
    rng = np.random.default_rng(6000)
    rows = []
    for site in SITES:
        site_data = predictions[predictions.site == site]
        labels = site_data.groupby("row").y.first().to_numpy()
        controls, cases = np.flatnonzero(labels == 0), np.flatnonzero(labels == 1)
        samples = np.column_stack([
            rng.choice(controls, (1000, len(controls))),
            rng.choice(cases, (1000, len(cases))),
        ])
        for model, group in site_data.groupby("model"):
            scores = group.pivot(index="row", columns="repeat", values="score").to_numpy().T
            by_repeat = np.array([metrics(labels, score) for score in scores])
            bootstrap = np.array([
                np.mean([metrics(labels[rows], score[rows]) for score in scores], axis=0)
                for rows in samples
            ])
            for j, metric in enumerate(METRICS):
                low, high = np.percentile(bootstrap[:, j], [2.5, 97.5])
                rows.append((site, model, len(controls), len(cases), metric,
                             by_repeat[:, j].mean(), by_repeat[:, j].min(),
                             by_repeat[:, j].max(), low, high))
    summary = pd.DataFrame(rows, columns=[
        "site", "model", "controls", "asd", "metric", "mean", "repeat_min",
        "repeat_max", "bootstrap_low", "bootstrap_high",
    ])
    summary.to_csv(OUT / "site_metrics.csv", index=False)
    return summary


def figures(repeats, site, tuning):
    plt.style.use("seaborn-v0_8-whitegrid")
    colors = ["#34445b", "#007f78", "#925536"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), layout="constrained")
    for model, color in zip((LASSO, RIDGE, PCA), colors):
        data = repeats[repeats.model == model]
        axes[0].plot(data.repeat, data.auc, "o-", label=model, color=color)
    axes[0].set(xlabel="Outer repeat", ylabel="Pooled ROC AUC", xticks=range(1, 6),
                title="Paired repeated cross-validation")
    axes[0].legend(frameon=False, fontsize=9)
    pca = tuning[tuning.model == PCA].groupby(["repeat", "fold", "setting"]).auc.mean().unstack()
    axes[1].boxplot([pca[k] for k in COMPONENTS], tick_labels=COMPONENTS)
    axes[1].set(xlabel="Number of components", ylabel="Mean inner-fold ROC AUC",
                title="PCA + LDA tuning across 25 outer folds")
    fig.savefig(OUT / "repeated_cv.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(9, 6), layout="constrained", sharex=True)
    for ax, metric in zip(axes.flat, METRICS):
        for offset, model, color in zip((-.19, 0, .19), (LASSO, RIDGE, PCA), colors):
            data = site[(site.metric == metric) & (site.model == model)].set_index("site").loc[list(SITES)]
            ax.errorbar(np.arange(3) + offset, data["mean"],
                        yerr=[data["mean"] - data.bootstrap_low, data.bootstrap_high - data["mean"]],
                        fmt="o", capsize=3, label=model, color=color)
        ax.set(title=metric.upper() if metric == "auc" else metric.title(),
               ylim=(0, 1.04), xticks=np.arange(3), xticklabels=SITES)
    axes[0, 0].legend(frameon=False, fontsize=8, loc="lower left")
    fig.savefig(OUT / "site_performance.png", dpi=180)
    plt.close(fig)


def main():
    x, y, site = training_data()
    strata = np.char.add(site.astype(str), y.astype(str))
    predictions, tuning, fixed_pca = [], [], []
    for repeat, seed in enumerate(OUTER_SEEDS, 1):
        split = StratifiedKFold(5, shuffle=True, random_state=seed)
        for fold, (tr, va) in enumerate(split.split(x, strata), 1):
            ridge, k, results = tune(x, y, tr, strata, seed * 10 + fold, repeat, fold)
            tuning.append(results)
            a, b = preprocess(x[tr], x[va])
            full_a, full_b = principal_scores(a, b)
            component_scores = {j: lda(full_a, y[tr], full_b, j) for j in COMPONENTS}
            scores = {
                LASSO: fixed_lasso(a, y[tr], b),
                RIDGE: ridge_score(full_a, y[tr], full_b, ridge),
                PCA: component_scores[k],
            }
            for j, score in component_scores.items():
                fixed_pca.append((repeat, fold, j, *metrics(y[va], score)))
            for model, score in scores.items():
                predictions.append(pd.DataFrame({
                    "repeat": repeat, "fold": fold, "row": va, "site": site[va],
                    "y": y[va], "model": model, "score": score,
                }))
            print(f"Repeat {repeat}, fold {fold}: ridge lambda={ridge:.4g}, PCA k={k}", flush=True)
    predictions = pd.concat(predictions, ignore_index=True)
    tuning = pd.concat(tuning, ignore_index=True)
    pd.DataFrame(fixed_pca, columns=["repeat", "fold", "components", *METRICS]).to_csv(
        OUT / "pca_fixed_fold_metrics.csv", index=False)
    repeats = summarize(predictions, tuning)
    site = site_summary(predictions)
    figures(repeats, site, tuning)
    metadata = {
        "input_sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(),
        "outer_seeds": OUTER_SEEDS,
        "python": platform.python_version(),
        "dependencies": {name: version(name) for name in
                         ("numpy", "scipy", "pandas", "scikit-learn", "matplotlib", "threadpoolctl")},
    }
    (OUT / "run_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")


if __name__ == "__main__":
    with threadpool_limits(limits=2, user_api="blas"):
        main()
