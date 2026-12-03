"""Estimate exploratory longitudinal models for H1 (NB2) and H2 (GEE logit).

By default reads the committed anonymized panel CSVs in data/anonymized/ so that all
published statistical tables in outputs/models/ can be reproduced directly without raw
bibliographic exports.

Usage:
    python code/03_estimate_models.py --drop-team   # Reproduces outputs/models/principal_reduced/
    python code/03_estimate_models.py               # Reproduces outputs/models/initial_collinearity_archive/
"""

from __future__ import annotations

import argparse
import json
import pathlib
import warnings

import numpy as np
import pandas as pd
import patsy
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.outliers_influence import variance_inflation_factor


def resolve_panel_paths(panel_dir: pathlib.Path) -> list[tuple[pathlib.Path, str]]:
    """Support both clean English anonymized filenames and legacy internal filenames."""
    english_complete = panel_dir / "panel_author_period_complete.csv"
    english_no_mega = panel_dir / "panel_author_period_no_mega_team.csv"
    if english_complete.exists() and english_no_mega.exists():
        return [(english_complete, "complete"), (english_no_mega, "no_mega_team")]

    legacy_complete = panel_dir / "panel_autor_periodo.csv"
    legacy_no_mega = panel_dir / "panel_autor_periodo_sin_documento.csv"
    if legacy_complete.exists() and legacy_no_mega.exists():
        return [(legacy_complete, "complete"), (legacy_no_mega, "no_mega_team")]

    raise FileNotFoundError(f"Could not find longitudinal panel CSVs inside {panel_dir}")


def compute_vif_table(data: pd.DataFrame, rhs_terms: str, hypothesis: str) -> list[dict]:
    """Compute variance inflation factors for non-intercept predictors in the design matrix."""
    design = patsy.dmatrix(rhs_terms, data=data, return_type="dataframe")
    cols = [c for c in design.columns if c != "Intercept"]
    rename_map = {"intermed_sd": "intermed"}
    rows = []
    matrix = design.to_numpy()
    for idx, col_name in enumerate(design.columns):
        if col_name == "Intercept":
            continue
        vif_val = float(variance_inflation_factor(matrix, idx))
        rows.append({"hypothesis": hypothesis, "term": rename_map.get(col_name, col_name), "VIF": vif_val})
    return rows


def main() -> None:
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Estimate exploratory H1 (NB2) and H2 (GEE logit) models.")
    parser.add_argument("--panel-dir", default=str(repo_root / "data" / "anonymized"), help="Directory containing author-period panel CSVs.")
    parser.add_argument("--output-root", default=str(repo_root / "outputs" / "models"), help="Parent directory for model outputs.")
    parser.add_argument(
        "--drop-team",
        action="store_true",
        help="Omit redundant log(1 + mean_team) control to obtain the primary low-collinearity specification.",
    )
    args = parser.parse_args()

    panel_dir = pathlib.Path(args.panel_dir)
    dest_folder = "principal_reduced" if args.drop_team else "initial_collinearity_archive"
    out_dir = pathlib.Path(args.output_root) / dest_folder
    out_dir.mkdir(parents=True, exist_ok=True)

    summary_rows: list[dict] = []
    coef_rows: list[dict] = []
    effect_rows: list[dict] = []
    vif_rows: list[dict] = []
    warnings_log: list[dict] = []

    center = 0.0
    sd = 1.0

    for panel_path, scenario_label in resolve_panel_paths(panel_dir):
        df = pd.read_csv(panel_path)
        cluster_col = "node_id" if "node_id" in df.columns else "author_id"

        df["intermed_log"] = np.log1p(df["betweenness"] * 10000.0)
        # Anchor standardization scale to the complete giant-component sample.
        if scenario_label == "complete":
            center = float(df["intermed_log"].mean())
            sd = float(df["intermed_log"].std(ddof=0))
        df["intermed_sd"] = (df["intermed_log"] - center) / sd

        for col in ["pubs", "degree", "mean_team", "tenure"]:
            df[f"log_{col}"] = np.log1p(df[col])
        df["repeat_10pp"] = df["repeat_share"] / 0.1

        controls = (
            "log_pubs + log_degree + log_tenure + C(period)"
            if args.drop_team
            else "log_pubs + log_degree + log_mean_team + log_tenure + C(period)"
        )
        formulas = {
            "H1": f"new_collaborators ~ intermed_sd + {controls}",
            "H2": f"retained_leader ~ repeat_10pp + intermed_sd + {controls}",
        }

        for hyp, formula in formulas.items():
            data = df.copy() if hyp == "H1" else df[df["leader"]].copy()
            data["retained_leader"] = data["retained_leader"].astype(int)

            if scenario_label == "complete":
                _, rhs = formula.split("~", 1)
                vif_rows.extend(compute_vif_table(data, rhs.strip(), hyp))

            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                alpha = None
                if hyp == "H1":
                    initial = smf.glm(formula, data=data, family=sm.families.NegativeBinomial(alpha=1.0)).fit()
                    nb = smf.negativebinomial(formula, data=data).fit(
                        start_params=np.r_[initial.params, 2.0],
                        method="bfgs",
                        maxiter=500,
                        disp=False,
                        cov_type="cluster",
                        cov_kwds={"groups": data[cluster_col]},
                    )
                    alpha = float(nb.params["alpha"])
                    assert alpha > 0 and nb.mle_retvals.get("converged", False), str(nb.mle_retvals)
                    model = nb.model
                    result = nb
                    converged = bool(nb.mle_retvals["converged"])
                else:
                    family = sm.families.Binomial()
                    model = smf.gee(
                        formula,
                        groups=cluster_col,
                        data=data,
                        family=family,
                        cov_struct=sm.cov_struct.Independence(),
                    )
                    result = model.fit(maxiter=200, cov_type="robust")
                    converged = bool(result.converged)
                assert converged

            warnings_log.extend(
                {"scenario": scenario_label, "hypothesis": hyp, "message": str(w.message)}
                for w in caught
            )
            (out_dir / f"{hyp}_{scenario_label}.txt").write_text(result.summary().as_text(), encoding="utf-8")

            ci = result.conf_int()
            feature = "intermed_sd" if hyp == "H1" else "repeat_10pp"
            for term, beta in result.params.items():
                if term == "alpha":
                    continue
                coef_rows.append(
                    {
                        "scenario": scenario_label,
                        "hypothesis": hyp,
                        "term": term,
                        "beta": float(beta),
                        "se_cluster_author": float(result.bse[term]),
                        "p": float(result.pvalues[term]),
                        "ratio": float(np.exp(beta)),
                        "ci_low": float(np.exp(ci.loc[term, 0])),
                        "ci_high": float(np.exp(ci.loc[term, 1])),
                    }
                )

            exog = model.exog
            singular_vals = np.linalg.svd(exog, compute_uv=False)
            y = data["new_collaborators"] if hyp == "H1" else data["retained_leader"]
            mu = result.predict(data)
            variance = mu + alpha * (mu ** 2) if hyp == "H1" else mu * (1.0 - mu)
            pearson_disp = float(np.sum(((y - mu) ** 2) / np.maximum(variance, 1e-12)) / (len(data) - exog.shape[1]))

            summary_rows.append(
                {
                    "scenario": scenario_label,
                    "hypothesis": hyp,
                    "rows": len(data),
                    "authors": int(data[cluster_col].nunique()),
                    "positive_outcomes": int(y.gt(0).sum()),
                    "alpha": alpha,
                    "converged": converged,
                    "design_condition_number": float(singular_vals[0] / singular_vals[-1]),
                    "pearson_dispersion": pearson_disp,
                    "outcome_mean": float(y.mean()),
                    "outcome_variance": float(y.var()),
                    "zero_fraction": float(y.eq(0).mean()),
                    "mean_predicted": float(mu.mean()),
                    "observed_zero_fraction": float(y.eq(0).mean()),
                    "predicted_zero_fraction": float(np.mean((1.0 + alpha * mu) ** (-1.0 / alpha))) if hyp == "H1" else None,
                }
            )

            # Marginal adjusted predictions holding other covariates at observed sample values.
            if hyp == "H1":
                q90 = float(data["betweenness"].quantile(0.9))
                grid = [(0.0 - center) / sd, (np.log1p(q90 * 10000.0) - center) / sd]
                raw_vals = [0.0, q90]
            else:
                grid = [0.0, 5.0]
                raw_vals = [0.0, 0.5]

            for std_val, raw_val in zip(grid, raw_vals):
                cf = data.copy()
                cf[feature] = std_val
                pred = result.predict(cf)
                effect_rows.append(
                    {
                        "scenario": scenario_label,
                        "hypothesis": hyp,
                        "variable": feature,
                        "value_raw": raw_val,
                        "adjusted_mean": float(pred.mean()),
                    }
                )

    coef_df = pd.DataFrame(coef_rows)
    coef_df.to_csv(out_dir / "coefficients.csv", index=False)
    pd.DataFrame(summary_rows).to_csv(out_dir / "diagnostics.csv", index=False)
    pd.DataFrame(effect_rows).to_csv(out_dir / "adjusted_contrasts.csv", index=False)
    pd.DataFrame(vif_rows).to_csv(out_dir / "collinearity.csv", index=False)
    (out_dir / "warnings.json").write_text(json.dumps(warnings_log, indent=2), encoding="utf-8")
    (out_dir / "betweenness_scale.json").write_text(
        json.dumps({"transformation": "log1p(10000*normalized_betweenness)", "mean": center, "sd": sd}, indent=2),
        encoding="utf-8",
    )

    if args.drop_team:
        main_mask = ((coef_df["hypothesis"] == "H1") & (coef_df["term"] == "intermed_sd")) | (
            (coef_df["hypothesis"] == "H2") & (coef_df["term"] == "repeat_10pp")
        )
        coef_df[main_mask].to_csv(out_dir / "main_results.csv", index=False)

    print(f"Saved model outputs to {out_dir}")


if __name__ == "__main__":
    main()
