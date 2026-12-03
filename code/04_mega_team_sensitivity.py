"""Compare giant-component topology before vs. after removing the 264-author mega-team paper.

Retains co-authorship edges supported by at least one other document, recomputes
connected components, clustering, and transitivity on the anonymized giant component,
and produces comparison CSV/JSON tables and summary bar charts.

Usage:
    python code/04_mega_team_sensitivity.py
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components


def analyze_graph(nodes_df: pd.DataFrame, edges_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Compute giant-component topological indicators from node and edge tables."""
    nodes = nodes_df.copy()
    ids = list(nodes["node_id"])
    ix = {nid: idx for idx, nid in enumerate(ids)}

    src_idx = edges_df["source_id"].map(ix).to_numpy()
    dst_idx = edges_df["target_id"].map(ix).to_numpy()
    n_nodes = len(nodes)
    n_edges = len(edges_df)

    adj = coo_matrix(
        (np.ones(2 * n_edges, dtype=np.int64), (np.r_[src_idx, dst_idx], np.r_[dst_idx, src_idx])),
        shape=(n_nodes, n_nodes),
    ).tocsr()

    n_comp, comp_ids = connected_components(adj, directed=False)
    sizes = np.bincount(comp_ids)
    order = np.argsort(-sizes)
    ranks = {int(c): r + 1 for r, c in enumerate(order)}

    degree = np.asarray(adj.sum(axis=1)).ravel().astype(int)
    strength = collections.Counter()
    for r in edges_df.itertuples():
        strength[r.source_id] += r.weight
        strength[r.target_id] += r.weight

    nodes["degree"] = degree
    nodes["strength"] = nodes["node_id"].map(strength).fillna(0).astype(int)
    nodes["component_rank"] = [ranks[int(c)] for c in comp_ids]
    nodes["component_size"] = sizes[comp_ids]

    giant = nodes[nodes["component_rank"].eq(1)]
    giant_set = set(giant["node_id"])
    giant_edges = edges_df[edges_df["source_id"].isin(giant_set) & edges_df["target_id"].isin(giant_set)]

    giant_adj = adj[comp_ids == order[0]][:, comp_ids == order[0]]
    gd = giant["degree"].to_numpy()
    triangles = np.asarray((giant_adj @ giant_adj).multiply(giant_adj).sum(axis=1)).ravel() / 2.0
    clustering = np.divide(2.0 * triangles, gd * (gd - 1), out=np.zeros(len(gd)), where=gd > 1)

    metrics = {
        "giant_component_authors": len(giant),
        "giant_component_edges": len(giant_edges),
        "giant_component_core_authors": int(giant["is_core"].sum()),
        "giant_component_mean_degree": float(gd.mean()),
        "giant_component_median_degree": float(np.median(gd)),
        "giant_component_max_degree": int(gd.max()),
        "giant_component_density": 2.0 * len(giant_edges) / (len(giant) * (len(giant) - 1)),
        "giant_component_mean_clustering": float(clustering.mean()),
        "giant_component_transitivity": float(2.0 * triangles.sum() / (gd * (gd - 1)).sum()),
        "giant_component_repeat_edges": int(giant_edges["weight"].gt(1).sum()),
        "subnetwork_components_within_former_giant": int(n_comp),
        "subnetwork_isolates": int(np.sum(degree == 0)),
    }
    return nodes, giant, giant_edges, metrics


def plot_comparison(before_m: dict, after_m: dict, out_dir: pathlib.Path) -> None:
    """Render side-by-side giant-component sensitivity figure (matching figS3)."""
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12, "svg.fonttype": "none"})
    fig, axes = plt.subplots(1, 3, figsize=(14, 6), facecolor="#f6f8fa")
    blue, orange = "#167d92", "#d99535"

    panels = [
        ("giant_component_authors", "Connected identifiers"),
        ("giant_component_edges", "Co-authorship links"),
        ("giant_component_core_authors", "Core corpus identifiers"),
    ]
    for ax, (key, title) in zip(axes, panels):
        vals = [before_m[key], after_m[key]]
        ax.set_facecolor("#f6f8fa")
        bars = ax.bar([0, 1], vals, color=[blue, orange], width=0.56)
        for bar, val in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                val + max(vals) * 0.035,
                f"{val:,}",
                ha="center",
                fontsize=16,
                fontweight="bold",
                color="#183046",
            )
        ax.set_ylim(0, max(vals) * 1.2)
        ax.set_xticks([0, 1], ["With mega-team", "Without mega-team"], fontsize=11)
        ax.set_title(title, fontsize=14, pad=20, loc="left", color="#183046")
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color("#aabac7")
        ax.tick_params(left=False, labelleft=False)
        ax.yaxis.grid(False)

    fig.suptitle(
        "How much does the giant component change when excluding the 264-author mega-team?",
        x=0.055,
        y=0.97,
        ha="left",
        fontsize=18,
        fontweight="bold",
        color="#183046",
    )
    fig.text(0.055, 0.88, "Single mega-team document removed; co-authorships supported by other papers are retained.", fontsize=12, color="#52697a")
    fig.text(
        0.055,
        0.07,
        f"All {after_m['giant_component_core_authors']} core corpus identifiers remain connected inside the giant component.",
        fontsize=15,
        fontweight="bold",
        color="#167d92",
    )
    fig.text(
        0.055,
        0.025,
        "Source: anonymized BibFusion network tables. Exploratory structural sensitivity comparison.",
        fontsize=10,
        color="#52697a",
    )
    plt.subplots_adjust(left=0.055, right=0.97, top=0.72, bottom=0.2, wspace=0.3)
    fig.savefig(out_dir / "figS3_giant_component_sensitivity_rebuilt.png", dpi=180)
    plt.close(fig)


def main() -> None:
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Verify giant-component metrics with and without the 264-author mega-team.")
    parser.add_argument("--anon-dir", default=str(repo_root / "data" / "anonymized"))
    parser.add_argument("--out-dir", default=str(repo_root / "outputs" / "sensitivity_check"))
    args = parser.parse_args()

    anon = pathlib.Path(args.anon_dir)
    out = pathlib.Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    nodes_c = pd.read_csv(anon / "giant_component_nodes_complete.csv")
    edges_c = pd.read_csv(anon / "giant_component_edges_complete.csv")
    nodes_nm = pd.read_csv(anon / "giant_component_nodes_no_mega_team.csv")
    edges_nm = pd.read_csv(anon / "giant_component_edges_no_mega_team.csv")

    _, gb, _, mb = analyze_graph(nodes_c, edges_c)
    _, ga, _, ma = analyze_graph(nodes_nm, edges_nm)

    lost_core = set(gb.loc[gb["is_core"], "node_id"]) - set(ga.loc[ga["is_core"], "node_id"])
    assert not lost_core, f"Unexpected core identifiers lost from giant component: {lost_core}"
    assert math.isclose(mb["giant_component_authors"], 9893)
    assert math.isclose(ma["giant_component_authors"], 9637)

    comp_df = pd.DataFrame(
        [{"metric": k, "with_mega_team": v, "without_mega_team": ma[k], "change": ma[k] - v} for k, v in mb.items()]
    )
    comp_df.to_csv(out / "giant_component_check.csv", index=False)
    plot_comparison(mb, ma, out)
    print(json.dumps({"with_mega_team": mb, "without_mega_team": ma}, indent=2))


if __name__ == "__main__":
    main()
