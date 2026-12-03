"""Construct core-corpus and reference-expanded co-authorship networks from BibFusion tables.

Usage:
    python code/01_build_network.py --input data/raw/bibfusion --output outputs/network_build --anonymize
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import itertools
import json
import math
import pathlib
import re
import xml.etree.ElementTree as ET

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, laplacian
from scipy.sparse.linalg import eigsh


def extract_openalex_work_id(value: str) -> str:
    """Extract canonical OpenAlex work ID (e.g., W123456789) if present."""
    match = re.search(r"OPENALEX\.ORG/(W\d+)", str(value).upper())
    return match.group(1) if match else ""


def build_anonymous_map(raw_ids: set[str], salt: str = "DEM-A13-ANON-v1|") -> dict[str, str]:
    """Deterministically map raw PersonID tokens to sequential string integers '1'..'N'."""
    keyed = sorted(
        (hashlib.sha256(f"{salt}{raw_id}".encode("utf-8")).hexdigest(), raw_id)
        for raw_id in raw_ids
    )
    return {raw_id: str(idx) for idx, (_, raw_id) in enumerate(keyed, start=1)}


def resolve_documents(
    articles: pd.DataFrame,
    article_author: pd.DataFrame,
) -> tuple[dict[str, set[str]], dict[str, dict], list[dict]]:
    """Resolve documents strictly by unique identifiers (DOI -> OpenAlex -> SR)."""
    articles = articles.copy()
    articles["oa"] = articles["link"].map(extract_openalex_work_id)
    articles["doc"] = articles.apply(
        lambda r: (
            f"doi:{r['__doi_norm'].lower()}"
            if r["__doi_norm"]
            else (f"oa:{r['oa']}" if r["oa"] else f"sr:{r['SR']}")
        ),
        axis=1,
    )

    # Back-resolve missing-DOI rows pointing to an unambiguously identified OpenAlex work.
    for oa_id, group in articles[articles["oa"].ne("")].groupby("oa"):
        doi_keys = {k for k in group["doc"] if k.startswith("doi:")}
        if len(doi_keys) == 1:
            articles.loc[articles["oa"].eq(oa_id), "doc"] = next(iter(doi_keys))

    sr_candidates = {sr: grp for sr, grp in articles.groupby("SR", sort=False)}
    docs: dict[str, set[str]] = {}
    unresolved_audit: list[dict] = []

    for row in article_author.to_dict("records"):
        matches = sr_candidates.get(row["SR"])
        if matches is None:
            unresolved_audit.append({**row, "reason": "SR_missing_document_metadata"})
            continue

        keys = set(matches["doc"])
        if len(keys) > 1:
            wk = extract_openalex_work_id(row.get("openalex_work_id", ""))
            exact = matches[matches["oa"].eq(wk)] if wk else matches.iloc[0:0]
            keys = set(exact["doc"])

        if len(keys) != 1:
            unresolved_audit.append({**row, "reason": "SR_ambiguous_no_unique_link"})
            continue

        docs.setdefault(next(iter(keys)), set()).add(row["PersonID"])

    metadata = {
        doc_key: {
            "main": any(grp["__is_main"].str.lower().eq("true")),
            "sr": " | ".join(sorted(set(grp["SR"]))),
            "title": next((t for t in grp["title"] if t), ""),
            "year": next((y for y in grp["year"] if y), ""),
        }
        for doc_key, grp in articles.groupby("doc", sort=False)
    }
    return docs, metadata, unresolved_audit


def compute_component_layout(adj, labels: np.ndarray, order: np.ndarray, n_nodes: int) -> np.ndarray:
    """Pack connected components into disjoint rectangular cells using spectral coordinates."""
    positions = np.zeros((n_nodes, 2))
    rng = np.random.default_rng(13)
    cursor_x, cursor_y, row_height = 0.0, 0.0, 0.0
    max_width = max(50.0, math.sqrt(n_nodes) * 2.9)

    for comp_id in order:
        ids = np.flatnonzero(labels == comp_id)
        size = len(ids)
        side = max(1.5, math.sqrt(size) * 1.6)
        if cursor_x + side > max_width:
            cursor_x = 0.0
            cursor_y += row_height + 1.0
            row_height = 0.0

        if size > 3:
            norm_lap = laplacian(adj[ids][:, ids], normed=True)
            try:
                _, vec = eigsh(norm_lap, k=3, which="SM", v0=rng.normal(size=size), tol=0.005, maxiter=3000)
                xy = vec[:, 1:3]
                for col in range(2):
                    xy[:, col] = pd.Series(xy[:, col]).rank(method="first").to_numpy() / (size - 1)
            except Exception:
                xy = rng.random((size, 2))
        else:
            theta = np.arange(size) * 2 * np.pi / max(size, 1)
            xy = np.column_stack((np.cos(theta), np.sin(theta))) * 0.35 + 0.5

        positions[ids] = xy * max(0.5, side - 1.0) + [cursor_x + 0.5, cursor_y + 0.5]
        cursor_x += side + 1.0
        row_height = max(row_height, side)

    return positions


def write_gexf(nodes_df: pd.DataFrame, edges_df: pd.DataFrame, out_path: pathlib.Path) -> None:
    """Serialize node and edge DataFrames as Gephi-compatible GEXF 1.2 XML."""
    ns = "http://www.gexf.net/1.2draft"
    ET.register_namespace("", ns)
    root = ET.Element(f"{{{ns}}}gexf", version="1.2")
    graph = ET.SubElement(root, "graph", defaultedgetype="undirected", mode="static")

    node_attrs = ET.SubElement(graph, "attributes", {"class": "node"})
    for col, typ in [("is_core", "boolean"), ("publications", "integer"), ("degree", "integer"), ("component_rank", "integer")]:
        ET.SubElement(node_attrs, "attribute", id=col, title=col, type=typ)

    edge_attrs = ET.SubElement(graph, "attributes", {"class": "edge"})
    for col, typ in [("core_weight", "integer"), ("reference_weight", "integer"), ("fractional_weight", "double")]:
        ET.SubElement(edge_attrs, "attribute", id=col, title=col, type=typ)

    nodes_el = ET.SubElement(graph, "nodes")
    for row in nodes_df.to_dict("records"):
        el = ET.SubElement(nodes_el, "node", id=str(row["node_id"]), label=str(row["label"]))
        av = ET.SubElement(el, "attvalues")
        for col in ["is_core", "publications", "degree", "component_rank"]:
            ET.SubElement(av, "attvalue", {"for": col, "value": str(row[col]).lower()})

    edges_el = ET.SubElement(graph, "edges")
    for idx, row in enumerate(edges_df.to_dict("records")):
        el = ET.SubElement(
            edges_el,
            "edge",
            id=str(idx),
            source=str(row["source_id"]),
            target=str(row["target_id"]),
            weight=str(row["weight"]),
        )
        av = ET.SubElement(el, "attvalues")
        for col in ["core_weight", "reference_weight", "fractional_weight"]:
            ET.SubElement(av, "attvalue", {"for": col, "value": str(row[col])})

    ET.ElementTree(root).write(out_path, encoding="utf-8", xml_declaration=True)


def save_overview_figure(graphs: dict, summary: dict, fig_dir: pathlib.Path) -> None:
    """Plot side-by-side comparison of the core-only and reference-expanded networks."""
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "svg.fonttype": "none"})
    fig, axes = plt.subplots(1, 2, figsize=(16, 9), facecolor="#f7f8fa")
    panels = [("core_corpus", "Core corpus articles"), ("expanded_network", "Core corpus + cited references")]

    for ax, (mode, title) in zip(axes, panels):
        g = graphs[mode]
        nt = g["nodes"]
        xy = g["positions"]
        edges = g["edges"]
        ax.set_facecolor("#f7f8fa")

        segments = np.array([[xy[g["ix"][r.source_id]], xy[g["ix"][r.target_id]]] for r in edges.itertuples()])
        if len(segments):
            ax.add_collection(LineCollection(segments, colors="#637386", linewidths=0.22, alpha=0.12, rasterized=True))

        colors = np.where(nt["is_core"], "#147d92", "#e6a343")
        sizes = 2 + np.sqrt(nt["degree"].to_numpy() + 1) * 1.4
        ax.scatter(xy[:, 0], xy[:, 1], s=sizes, c=colors, linewidths=0, alpha=0.85, rasterized=True)
        ax.autoscale()
        ax.set_aspect("equal")
        ax.invert_yaxis()
        ax.axis("off")

        st = summary[mode]
        ax.set_title(
            f"{title}\n{st['author_identifiers']:,} identifiers · {st['coauthorship_edges']:,} links\n{st['connected_components']:,} components",
            loc="left",
            fontsize=15,
            pad=18,
            color="#183046",
        )

    fig.suptitle("Scientific collaboration in DEM and its bibliographic reference context", x=0.055, y=0.98, ha="left", fontsize=22, fontweight="bold", color="#183046")
    fig.text(0.055, 0.055, "Teal: core corpus identifiers    •    Ochre: identifiers added from cited references", color="#183046", fontsize=12)
    fig.text(
        0.055,
        0.025,
        "Each edge denotes co-authorship. All nodes included with independent component packing; inter-component distance is non-metric.",
        fontsize=9,
        color="#536273",
    )
    plt.subplots_adjust(left=0.045, right=0.98, top=0.84, bottom=0.13, wspace=0.08)
    fig.savefig(fig_dir / "network_expansion_overview.png", dpi=180)
    fig.savefig(fig_dir / "network_expansion_overview.svg")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build core and expanded co-authorship networks from BibFusion exports.")
    parser.add_argument("--input", default="data/raw/bibfusion", help="Directory containing BibFusion All_*.csv tables.")
    parser.add_argument("--output", default="outputs/network_build", help="Directory for built network outputs.")
    parser.add_argument("--anonymize", action="store_true", help="Strip personal names and replace PersonID with salted SHA-256 integer IDs.")
    parser.add_argument("--write-gexf", action="store_true", help="Also export GEXF graph files.")
    args = parser.parse_args()

    src = pathlib.Path(args.input)
    out = pathlib.Path(args.output)
    (out / "data").mkdir(exist_ok=True, parents=True)
    (out / "figures").mkdir(exist_ok=True, parents=True)

    articles = pd.read_csv(src / "All_Articles.csv", dtype=str).fillna("")
    article_author = pd.read_csv(src / "All_ArticleAuthor.csv", dtype=str).fillna("")
    authors = pd.read_csv(src / "All_Authors.csv", dtype=str).fillna("")

    docs, metadata, audit = resolve_documents(articles, article_author)
    core_authors = {pid for doc_id, pids in docs.items() if metadata[doc_id]["main"] for pid in pids}

    raw_names = {
        r.PersonID: (r.AuthorFullName or r.AuthorName or r.PersonID)
        for r in authors.itertuples()
    }

    all_resolved_ids = {pid for pids in docs.values() for pid in pids}
    anon_map = build_anonymous_map(all_resolved_ids) if args.anonymize else {pid: pid for pid in all_resolved_ids}

    if not args.anonymize:
        pd.DataFrame(audit).to_csv(out / "data" / "unresolved_relations.csv", index=False)
        doc_records = [
            {
                "document_id": k,
                "is_core": metadata[k]["main"],
                "n_authors": len(v),
                "year": metadata[k]["year"],
                "title": metadata[k]["title"],
                "SR": metadata[k]["sr"],
            }
            for k, v in docs.items()
        ]
        pd.DataFrame(doc_records).to_csv(out / "data" / "documents_used.csv", index=False)

    graphs = {}
    summary: dict = {}

    for mode, label_key in [("corpus", "core_corpus"), ("expanded", "expanded_network")]:
        selected = {k: v for k, v in docs.items() if mode == "expanded" or metadata[k]["main"]}
        nodes = sorted(set().union(*selected.values()))
        ix = {pid: i for i, pid in enumerate(nodes)}
        edges: dict[tuple[str, str], list] = {}
        pubs = collections.Counter()
        pubs_core = collections.Counter()

        for doc_id, pids in selected.items():
            n_team = len(pids)
            is_main = int(metadata[doc_id]["main"])
            for pid in pids:
                pubs[pid] += 1
                pubs_core[pid] += is_main
            for u, v in itertools.combinations(sorted(pids), 2):
                entry = edges.setdefault((u, v), [0, 0, 0.0])
                entry[0] += 1
                entry[1] += is_main
                entry[2] += 1.0 / (n_team - 1)

        pairs = list(edges)
        ii = [ix[u] for u, _ in pairs]
        jj = [ix[v] for _, v in pairs]
        adj = coo_matrix((np.ones(2 * len(pairs)), (ii + jj, jj + ii)), shape=(len(nodes), len(nodes))).tocsr()

        n_comp, comp_labels = connected_components(adj, directed=False)
        comp_sizes = np.bincount(comp_labels)
        order = np.argsort(-comp_sizes)
        rank = {int(c): r + 1 for r, c in enumerate(order)}

        deg = np.asarray(adj.sum(axis=1)).ravel().astype(int)
        strength = collections.Counter()
        for (u, v), e in edges.items():
            strength[u] += e[0]
            strength[v] += e[0]

        assert sum(pubs.values()) == sum(len(v) for v in selected.values())
        assert int(deg.sum()) == 2 * len(edges)
        assert all(u != v for u, v in edges)

        positions = compute_component_layout(adj, comp_labels, order, len(nodes))
        node_rows = []
        for i, pid in enumerate(nodes):
            out_id = anon_map[pid]
            node_rows.append(
                {
                    "node_id": out_id,
                    "label": out_id if args.anonymize else raw_names.get(pid, pid),
                    "is_core": pid in core_authors,
                    "publications": pubs[pid],
                    "core_publications": pubs_core[pid],
                    "degree": int(deg[i]),
                    "strength": strength[pid],
                    "component_rank": rank[int(comp_labels[i])],
                    "component_size": int(comp_sizes[comp_labels[i]]),
                }
            )
        nt = pd.DataFrame(node_rows)

        edge_rows = []
        for (u, v), e in edges.items():
            su, sv = anon_map[u], anon_map[v]
            edge_rows.append(
                {
                    "source_id": su,
                    "target_id": sv,
                    "weight": e[0],
                    "core_weight": e[1],
                    "reference_weight": e[0] - e[1],
                    "fractional_weight": e[2],
                }
            )
        et = pd.DataFrame(edge_rows)

        nt.to_csv(out / "data" / f"nodes_{label_key}.csv", index=False)
        et.to_csv(out / "data" / f"edges_{label_key}.csv", index=False)
        if args.write_gexf:
            write_gexf(nt, et, out / f"network_{label_key}.gexf")

        summary[label_key] = {
            "documents_with_authors": len(selected),
            "documents_with_2plus_authors": sum(len(v) > 1 for v in selected.values()),
            "author_identifiers": len(nodes),
            "coauthorship_edges": len(edges),
            "connected_components": int(n_comp),
            "isolated_authors": int(np.sum(deg == 0)),
            "largest_component_size": int(comp_sizes.max()),
            "largest_component_pct": round(100.0 * comp_sizes.max() / len(nodes), 2),
        }
        out_ix = {anon_map[pid]: i for i, pid in enumerate(nodes)}
        graphs[label_key] = {"nodes": nt, "edges": et, "positions": positions, "ix": out_ix}

    summary["audit"] = {
        "article_rows": len(articles),
        "rows_flagged_core": int(articles["__is_main"].str.lower().eq("true").sum()),
        "canonical_core_documents": sum(m["main"] for m in metadata.values()),
        "original_author_article_relations": len(article_author),
        "excluded_relations": len(audit),
        "exclusion_reasons": dict(collections.Counter(x["reason"] for x in audit)),
        "persons_with_multiple_openalex_ids": int(
            (article_author[article_author["OpenAlexAuthorID"].ne("")].groupby("PersonID")["OpenAlexAuthorID"].nunique() > 1).sum()
        ),
        "core_documents_year_2026": int(
            (articles["__is_main"].str.lower().eq("true") & articles["year"].isin(["2026", "2026.0"])).sum()
        ),
    }

    exp_nodes = graphs["expanded_network"]["nodes"]
    exp_edges = graphs["expanded_network"]["edges"]
    core_anon = {anon_map[pid] for pid in core_authors if pid in anon_map}
    new_core_edges = exp_edges[
        exp_edges["core_weight"].eq(0) & exp_edges["source_id"].isin(core_anon) & exp_edges["target_id"].isin(core_anon)
    ]
    new_core_edges.to_csv(out / "data" / "new_edges_between_core_authors.csv", index=False)

    core_comp = dict(zip(graphs["core_corpus"]["nodes"]["node_id"], graphs["core_corpus"]["nodes"]["component_rank"]))
    summary["comparison"] = {
        "new_edges_among_core_authors_via_references": len(new_core_edges),
        "new_edges_bridging_core_components": sum(
            core_comp.get(r.source_id) != core_comp.get(r.target_id) for r in new_core_edges.itertuples()
        ),
        "core_authors_in_expanded_giant_component": int(((exp_nodes["component_rank"] == 1) & exp_nodes["is_core"]).sum()),
    }

    (out / "network_overview_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    save_overview_figure(graphs, summary, out / "figures")

    checksums = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(src.glob("*.csv"))}
    (out / "data" / "source_checksums_sha256.json").write_text(json.dumps(checksums, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
