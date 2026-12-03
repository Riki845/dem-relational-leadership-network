"""Build non-overlapping longitudinal author-period panels from harmonized BibFusion outputs.

Compiles brandes.cpp for exact unweighted normalized betweenness centrality, verifies
normalization on path and triangle graphs, and constructs both the complete giant-component
panel and the mega-team exclusion sensitivity panel (excluding doi:10.1186/s13017-021-00389-6).

Usage:
    python code/02_prepare_panel.py --bibfusion-dir data/raw/bibfusion --nodes-csv outputs/network_build/data/nodes_expanded_network.csv --output data/anonymized --anonymize
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import itertools
import json
import os
import pathlib
import re
import subprocess

import numpy as np
import pandas as pd

MEGA_TEAM_DOC_KEY = "doi:10.1186/s13017-021-00389-6"
PERIODS = [(2017, 2019), (2020, 2022), (2023, 2025)]


def extract_openalex_work_id(value: str) -> str:
    """Extract canonical OpenAlex work ID if present."""
    match = re.search(r"OPENALEX\.ORG/(W\d+)", str(value).upper())
    return match.group(1) if match else ""


def compile_and_verify_brandes(code_dir: pathlib.Path) -> pathlib.Path:
    """Compile brandes.cpp and verify exact betweenness normalization on 3-node test graphs."""
    exe_name = "brandes.exe" if os.name == "nt" else "brandes"
    exe_path = code_dir / exe_name
    cpp_path = code_dir / "brandes.cpp"

    subprocess.run(["g++", "-O3", "-std=c++17", str(cpp_path), "-o", str(exe_path)], check=True)

    path_out = subprocess.check_output([str(exe_path)], input="3 2\n0 1\n1 2\n", text=True)
    assert np.allclose(np.fromstring(path_out, sep="\n"), [0.0, 1.0, 0.0])

    tri_out = subprocess.check_output([str(exe_path)], input="3 3\n0 1\n1 2\n0 2\n", text=True)
    assert np.allclose(np.fromstring(tri_out, sep="\n"), 0.0)
    return exe_path


def build_anonymous_map(raw_ids: set[str], salt: str = "DEM-A13-ANON-v1|") -> dict[str, int]:
    """Deterministically map raw PersonID tokens to sequential integers 1..N."""
    keyed = sorted(
        (hashlib.sha256(f"{salt}{raw_id}".encode("utf-8")).hexdigest(), raw_id)
        for raw_id in raw_ids
    )
    return {raw_id: idx for idx, (_, raw_id) in enumerate(keyed, start=1)}


def resolve_giant_documents(
    articles: pd.DataFrame,
    article_author: pd.DataFrame,
    giant_ids: set[str],
) -> tuple[dict[str, set[str]], dict[str, dict], dict[str, set[str]], list[dict]]:
    """Resolve documents linked to the complete giant component and filter for unambiguous years."""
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

    for oa_id, grp in articles[articles["oa"].ne("")].groupby("oa"):
        doi_keys = {k for k in grp["doc"] if k.startswith("doi:")}
        if len(doi_keys) == 1:
            articles.loc[articles["oa"].eq(oa_id), "doc"] = next(iter(doi_keys))

    candidates = {sr: grp for sr, grp in articles.groupby("SR", sort=False)}
    docs: dict[str, set[str]] = {}
    for row in article_author.to_dict("records"):
        matches = candidates.get(row["SR"])
        if matches is None:
            continue
        keys = set(matches["doc"])
        if len(keys) > 1:
            wk = extract_openalex_work_id(row.get("openalex_work_id", ""))
            keys = set(matches.loc[matches["oa"].eq(wk), "doc"]) if wk else set()
        if len(keys) != 1:
            continue
        docs.setdefault(next(iter(keys)), set()).add(row["PersonID"])

    meta = {}
    for doc_key, grp in articles.groupby("doc", sort=False):
        yrs = set(pd.to_numeric(grp["year"], errors="coerce").dropna())
        good = [int(y) for y in yrs if y == int(y) and 1800 <= y <= 2026]
        meta[doc_key] = {
            "year": good[0] if len(good) == 1 and len(yrs) == 1 else None,
            "main": any(grp["__is_main"].eq("True")),
            "title": next((t for t in grp["title"] if t), ""),
            "SR": " | ".join(sorted(set(grp["SR"]))),
        }

    giant_docs = {k: v for k, v in docs.items() if v & giant_ids}
    assert all(len(v) == 1 or v <= giant_ids for v in giant_docs.values())

    valid_docs = {k: v & giant_ids for k, v in giant_docs.items() if meta[k]["year"] is not None}
    undated = [{"doc": k, **meta[k]} for k in giant_docs if k not in valid_docs]
    return valid_docs, meta, giant_docs, undated


def build_scenario_panel(
    valid_docs: dict[str, set[str]],
    meta: dict[str, dict],
    core_ids: set[str],
    id_map: dict[str, int] | dict[str, str],
    brandes_exe: pathlib.Path,
    exclude_mega_team: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    """Construct triennial snapshots and non-overlapping transition panels for one scenario."""
    source = {
        k: v
        for k, v in valid_docs.items()
        if not (exclude_mega_team and k == MEGA_TEAM_DOC_KEY)
    }

    local_first: dict[str, int] = {}
    local_history: dict[tuple[str, str], int] = {}
    for doc_id, pids in source.items():
        yr = meta[doc_id]["year"]
        for pid in pids:
            local_first[pid] = min(local_first.get(pid, yr), yr)
        for pair in itertools.combinations(sorted(pids), 2):
            local_history[pair] = min(local_history.get(pair, yr), yr)

    snapshots = []
    summaries = []
    id_col = "node_id" if isinstance(next(iter(id_map.values())), int) else "author_id"

    for start, end in PERIODS:
        selected = {k: v for k, v in source.items() if start <= meta[k]["year"] <= end}
        active = sorted(set().union(*selected.values()))
        ix = {pid: i for i, pid in enumerate(active)}
        edges: collections.Counter = collections.Counter()
        pubs: collections.Counter = collections.Counter()
        team_sum: collections.Counter = collections.Counter()

        for pids in selected.values():
            for pid in pids:
                pubs[pid] += 1
                team_sum[pid] += len(pids)
            edges.update(itertools.combinations(sorted(pids), 2))

        payload = f"{len(active)} {len(edges)}\n" + "".join(f"{ix[u]} {ix[v]}\n" for u, v in edges)
        res = subprocess.run([str(brandes_exe)], input=payload, text=True, capture_output=True, check=True)
        bc = np.fromstring(res.stdout, sep="\n")
        assert len(bc) == len(active)

        neighbors: dict[str, dict[str, int]] = {pid: {} for pid in active}
        for (u, v), weight in edges.items():
            neighbors[u][v] = weight
            neighbors[v][u] = weight

        cutoff = float(np.quantile(bc, 0.9)) if len(bc) else 0.0
        rows = []
        for i, pid in enumerate(active):
            nb = neighbors[pid]
            deg = len(nb)
            rows.append(
                {
                    "_raw_id": pid,
                    id_col: id_map[pid],
                    "is_core": pid in core_ids,
                    "start": start,
                    "end": end,
                    "period": f"{start}-{end}",
                    "pubs": pubs[pid],
                    "degree": deg,
                    "betweenness": float(bc[i]),
                    "repeat_share": sum(w >= 2 for w in nb.values()) / deg if deg else 0.0,
                    "mean_team": team_sum[pid] / pubs[pid],
                    "tenure": end - local_first[pid] + 1,
                    "leader": bool(bc[i] > 0 and bc[i] >= cutoff),
                    "has_collaborators": deg > 0,
                }
            )

        df = pd.DataFrame(rows)
        snapshots.append((df, neighbors))
        summaries.append(
            {
                "period": f"{start}-{end}",
                "documents": len(selected),
                "active_authors": len(active),
                "core_authors": int(df["is_core"].sum()),
                "edges": len(edges),
                "positive_betweenness": int((bc > 0).sum()),
                "leaders": int(df["leader"].sum()),
                "threshold": cutoff,
                "max_team": max(len(v) for v in selected.values()),
            }
        )

    panels = []
    for j in range(len(PERIODS) - 1):
        curr_df, _ = snapshots[j]
        next_df, next_neighbors = snapshots[j + 1]
        next_active_raw = set(next_df["_raw_id"])
        next_leaders_raw = set(next_df.loc[next_df["leader"], "_raw_id"])
        end_year = PERIODS[j][1]

        step = curr_df.copy()
        step["next_period"] = f"{PERIODS[j + 1][0]}-{PERIODS[j + 1][1]}"
        step["new_collaborators"] = [
            sum(local_history.get(tuple(sorted((pid, nbr))), 9999) > end_year for nbr in next_neighbors.get(pid, {}))
            for pid in step["_raw_id"]
        ]
        step["next_active"] = step["_raw_id"].isin(next_active_raw)
        step["next_leader"] = step["_raw_id"].isin(next_leaders_raw)
        step["retained_leader"] = step["leader"] & step["next_leader"]
        panels.append(step.drop(columns=["_raw_id"]))

    panel_df = pd.concat(panels, ignore_index=True).sort_values([id_col, "start"]).reset_index(drop=True)
    ind_df = pd.concat([s[0].drop(columns=["_raw_id"]) for s in snapshots], ignore_index=True).sort_values(["start", id_col]).reset_index(drop=True)

    assert (panel_df["new_collaborators"] >= 0).all()
    assert panel_df["end"].max() == 2022
    return panel_df, ind_df, summaries


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare longitudinal author-period panels.")
    parser.add_argument("--bibfusion-dir", default="data/raw/bibfusion", help="Folder with All_Articles.csv and All_ArticleAuthor.csv.")
    parser.add_argument("--nodes-csv", required=True, help="Nodes table containing giant component membership (component_rank == 1).")
    parser.add_argument("--output", default="data/anonymized", help="Output directory for panel CSVs.")
    parser.add_argument("--audit-dir", default="outputs/audit", help="Output directory for audit JSON files.")
    parser.add_argument("--anonymize", action="store_true", help="Output anonymized numeric node_id columns without personal names.")
    args = parser.parse_args()

    code_dir = pathlib.Path(__file__).resolve().parent
    brandes_exe = compile_and_verify_brandes(code_dir)

    bf_dir = pathlib.Path(args.bibfusion_dir)
    out_dir = pathlib.Path(args.output)
    audit_dir = pathlib.Path(args.audit_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    audit_dir.mkdir(parents=True, exist_ok=True)

    articles = pd.read_csv(bf_dir / "All_Articles.csv", dtype=str).fillna("")
    article_author = pd.read_csv(bf_dir / "All_ArticleAuthor.csv", dtype=str).fillna("")
    nodes_df = pd.read_csv(args.nodes_csv)

    id_col = "Id" if "Id" in nodes_df.columns else "node_id"
    comp_col = "componente" if "componente" in nodes_df.columns else "component_rank"
    core_col = "corpus" if "corpus" in nodes_df.columns else "is_core"

    giant_ids = set(nodes_df.loc[nodes_df[comp_col].eq(1), id_col].astype(str))
    core_ids = set(nodes_df.loc[nodes_df[core_col].astype(bool), id_col].astype(str))

    valid_docs, meta, giant_docs, undated = resolve_giant_documents(articles, article_author, giant_ids)
    id_map = build_anonymous_map(giant_ids) if args.anonymize else {pid: pid for pid in giant_ids}

    panel_c, ind_c, summ_c = build_scenario_panel(valid_docs, meta, core_ids, id_map, brandes_exe, exclude_mega_team=False)
    panel_nm, ind_nm, summ_nm = build_scenario_panel(valid_docs, meta, core_ids, id_map, brandes_exe, exclude_mega_team=True)

    panel_c.to_csv(out_dir / "panel_author_period_complete.csv", index=False)
    panel_nm.to_csv(out_dir / "panel_author_period_no_mega_team.csv", index=False)
    ind_c.to_csv(out_dir / "period_indicators_complete.csv", index=False)
    ind_nm.to_csv(out_dir / "period_indicators_no_mega_team.csv", index=False)

    year_counts = collections.Counter(meta[k]["year"] for k in valid_docs)
    audit_payload = {
        "giant_authors": len(giant_ids),
        "giant_documents": len(giant_docs),
        "dated_documents": len(valid_docs),
        "undated_or_conflicting": len(undated),
        "full_years": sorted(year_counts),
        "documents_2026": year_counts.get(2026, 0),
        "periods": summ_c,
        "sensitivity": summ_nm,
    }
    (audit_dir / "panel_preparation_audit.json").write_text(json.dumps(audit_payload, indent=2), encoding="utf-8")
    print("Panel preparation complete:", len(panel_c), "complete rows;", len(panel_nm), "no_mega_team rows.")


if __name__ == "__main__":
    main()
