"""Generate leadership transition summary and principal H1/H2 effect forest plot.

Reads directly from committed anonymized and model-output files so it runs cleanly
out of the box after cloning the repository.

Usage:
    python code/05_generate_summary_figures.py
"""

from __future__ import annotations

import argparse
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def compute_transitions(panel_df: pd.DataFrame, ind_df: pd.DataFrame) -> pd.DataFrame:
    """Compute period-to-period leadership persistence and turnover rates."""
    id_col = "node_id" if "node_id" in panel_df.columns else "author_id"
    rows = []
    for period, grp in panel_df.groupby("period"):
        next_period = grp["next_period"].iloc[0]
        initial_leaders = set(grp.loc[grp["leader"], id_col])
        next_leaders = set(ind_df.loc[(ind_df["period"] == next_period) & ind_df["leader"], id_col])
        persisted = len(initial_leaders & next_leaders)
        entrants = len(next_leaders - initial_leaders)
        rows.append(
            {
                "initial_period": period,
                "next_period": next_period,
                "initial_leaders": len(initial_leaders),
                "retained_leaders": persisted,
                "persistence_pct": 100.0 * persisted / len(initial_leaders),
                "next_leaders": len(next_leaders),
                "entrants_or_returners": entrants,
                "turnover_pct": 100.0 * entrants / len(next_leaders),
            }
        )
    return pd.DataFrame(rows)


def plot_principal_effects(results_df: pd.DataFrame, out_path: pathlib.Path) -> None:
    """Plot principal reduced-model H1 and H2 estimates across complete vs. no-mega-team samples."""
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "svg.fonttype": "none"})
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.7), facecolor="#f6f8fa")

    specs = [
        ("H1", "H1 · Brokerage & New Collaborators", "Incidence Rate Ratio (+1 SD transformed betweenness)"),
        ("H2", "H2 · Collaboration Recurrence & Retention", "Odds Ratio (+10 percentage points recurrence)"),
    ]
    for ax, (hyp, title, xlabel) in zip(axes, specs):
        ax.set_facecolor("#f6f8fa")
        sub = results_df[results_df["hypothesis"].eq(hyp)]
        for y_pos, scenario, color in [(1, "complete", "#167d92"), (0, "no_mega_team", "#d99535")]:
            row = sub[sub["scenario"].eq(scenario)].iloc[0]
            ax.errorbar(
                row["ratio"],
                y_pos,
                xerr=[[row["ratio"] - row["ci_low"]], [row["ci_high"] - row["ratio"]]],
                fmt="o",
                color=color,
                capsize=5,
                markersize=9,
                linewidth=2,
            )
            ax.text(
                row["ratio"],
                y_pos + 0.18,
                f"{row['ratio']:.2f} [{row['ci_low']:.2f}, {row['ci_high']:.2f}]",
                ha="center",
                fontsize=11,
                color="#183046",
            )
        ax.axvline(1.0, color="#7a8791", ls="--", lw=1)
        ax.set_yticks([0, 1], ["Excl. 264-author\npublication", "Complete giant\ncomponent"])
        ax.set_ylim(-0.55, 1.55)
        ax.set_xlim(0.9, 1.65)
        ax.set_xlabel(xlabel, fontsize=10)
        ax.set_title(title, loc="left", fontsize=13, pad=15)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.grid(axis="x", alpha=0.15)

    fig.suptitle(
        "Principal longitudinal estimates of relational leadership",
        x=0.045,
        y=0.98,
        ha="left",
        fontsize=20,
        fontweight="bold",
        color="#183046",
    )
    fig.text(0.045, 0.88, "Non-overlapping triennial windows · 2017–2019 → 2020–2022 → 2023–2025", fontsize=12, color="#536b7b")
    fig.text(
        0.045,
        0.045,
        "Nominal 95% confidence intervals clustered by author identifier. Reduced specifications; exploratory associations, not causal effects.",
        fontsize=10,
        color="#536b7b",
    )
    plt.subplots_adjust(left=0.15, right=0.98, top=0.74, bottom=0.23, wspace=0.45)
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def main() -> None:
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Regenerate leadership transitions CSV and principal effects forest plot.")
    parser.add_argument("--anon-dir", default=str(repo_root / "data" / "anonymized"))
    parser.add_argument("--model-dir", default=str(repo_root / "outputs" / "models" / "principal_reduced"))
    parser.add_argument("--out-dir", default=str(repo_root / "outputs" / "rebuilt_summaries"))
    args = parser.parse_args()

    anon_dir = pathlib.Path(args.anon_dir)
    model_dir = pathlib.Path(args.model_dir)
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    coef_df = pd.read_csv(model_dir / "coefficients.csv")
    main_mask = ((coef_df["hypothesis"] == "H1") & (coef_df["term"] == "intermed_sd")) | (
        (coef_df["hypothesis"] == "H2") & (coef_df["term"] == "repeat_10pp")
    )
    results_df = coef_df[main_mask].copy()
    results_df.to_csv(out_dir / "main_results.csv", index=False)

    panel_df = pd.read_csv(anon_dir / "panel_author_period_complete.csv")
    ind_df = pd.read_csv(anon_dir / "period_indicators_complete.csv")
    transitions = compute_transitions(panel_df, ind_df)
    transitions.to_csv(out_dir / "leadership_transitions.csv", index=False)

    plot_principal_effects(results_df, out_dir / "principal_model_effects.png")
    print(results_df[["scenario", "hypothesis", "ratio", "ci_low", "ci_high", "p"]].to_string(index=False))


if __name__ == "__main__":
    main()
