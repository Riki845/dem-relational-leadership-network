# Relational Leadership and Collaboration in the Scientific Network Surrounding Digital Entrepreneurial Marketing

Public replication archive for the manuscript:

> **Relational leadership and collaboration in the scientific network surrounding digital entrepreneurial marketing: An exploratory longitudinal analysis**

This repository provides all analysis code, **anonymized** author-period panels, **anonymized** co-authorship network tables (node and edge lists identifying author identifiers strictly by deterministic anonymous integers), aggregated period/sensitivity/replication tables, statistical model outputs, audit logs, and publication figures.

---

## Empirical Summary

We reconstruct the co-authorship network surrounding Digital Entrepreneurial Marketing (DEM) by integrating **377 deduplicated core corpus documents** (230 Scopus + 200 Web of Science Core Collection records, 53 duplicates removed) with **12,546 unique co-authored cited-reference documents** via BibFusion v1.0.0 (`9,893` author identifiers and `65,376` undirected co-authorship links in the principal complete giant component: `400` core identifiers [4.0%] and `9,493` reference-only identifiers [96.0%]).

Across two non-overlapping triennial transitions (`2017–2019 → 2020–2022 → 2023–2025`):

| Hypothesis / Model | Sample | Estimate (95% CI) | p-value | Observations | Finding |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **H1 (Brokerage → New collaborators)** | Complete giant component (`NB2`) | IRR = **1.150** (1.030–1.284) | 0.013 | 6,681 | Positive association in complete sample |
| **H1 Sensitivity** | Excluding 264-author paper (`NB2`) | IRR = **1.068** (0.969–1.178) | 0.184 | 6,426 | Attenuates; sensitive to mega-team inclusion |
| **H2 (Recurrence → Leadership retention)** | Complete giant component (`GEE`) | OR = **1.314** (1.108–1.559) | 0.002 | 669 (140 retained) | Positive association (+10 pp recurrence) |
| **H2 Sensitivity** | Excluding 264-author paper (`GEE`) | OR = **1.230** (1.037–1.458) | 0.018 | 643 (132 retained) | Persists when 264-author paper is excluded |
| **H1 Replication** | Scopus-derived giant component (`NB2`) | IRR = **1.260** (1.053–1.507) | 0.012 | 2,157 | Consistent direction in Scopus subset |
| **H2 Replication** | Scopus-derived giant component (`GEE`) | OR = **1.236** (0.899–1.699) | 0.191 | 223 (42 retained) | Positive point estimate; spans unity (`n = 223`) |

*All estimates are exploratory associations based on unedited BibFusion `PersonID` identifiers and retrospective giant-component membership; no causal effect is claimed.*

---

## Repository Structure

```text
dem-relational-leadership-network/
├── README.md
├── LICENSE
├── CITATION.cff
├── requirements.txt
├── .gitignore
├── .gitattributes
├── code/
│   ├── brandes.cpp                         # Exact unweighted normalized betweenness (C++17)
│   ├── 01_build_network.py                 # Core & expanded co-authorship graph builder
│   ├── 02_prepare_panel.py                 # Non-overlapping triennial panel constructor
│   ├── 03_estimate_models.py               # Exploratory NB2 (H1) & GEE logit (H2) estimator
│   ├── 04_mega_team_sensitivity.py         # Complete vs. no-264-author topology check
│   └── 05_generate_summary_figures.py      # Transition metrics & principal effects forest plot
├── data/
│   ├── raw/
│   │   └── README.md                       # Instructions to supply licensed Scopus/WoS exports
│   ├── anonymized/
│   │   ├── anonymization_manifest.json
│   │   ├── panel_author_period_complete.csv        (6,681 rows; integer node_id)
│   │   ├── panel_author_period_no_mega_team.csv    (6,426 rows; integer node_id)
│   │   ├── period_indicators_complete.csv          (8,653 rows; integer node_id)
│   │   ├── period_indicators_no_mega_team.csv      (8,398 rows; integer node_id)
│   │   ├── giant_component_nodes_complete.csv      (9,893 rows; integer node_id)
│   │   ├── giant_component_edges_complete.csv      (65,376 rows; integer endpoints)
│   │   ├── giant_component_nodes_no_mega_team.csv  (9,637 rows; integer node_id)
│   │   └── giant_component_edges_no_mega_team.csv  (30,656 rows; integer endpoints)
│   └── aggregated/
│       ├── annual_coverage.csv
│       ├── period_summary_complete.csv
│       ├── period_summary_no_mega_team.csv
│       ├── leadership_transitions.csv
│       ├── giant_component_comparison.csv
│       ├── giant_component_comparison_summary.json
│       ├── network_overview_summary.json
│       ├── scopus_replication_coverage.csv
│       └── scopus_replication_robustness.csv
├── outputs/
│   ├── models/
│   │   ├── principal_reduced/              # Primary models reported in Tables 2–3
│   │   └── initial_collinearity_archive/   # Archived initial models with log(1+mean_team)
│   └── audit/
│       ├── bibfusion_config.json
│       ├── bibfusion_table_summary.csv
│       ├── software_versions_longitudinal.json
│       ├── panel_preparation_audit.json
│       ├── optimization_verification.json
│       ├── final_validation.json
│       └── source_checksums_sha256.json
├── figures/
│   ├── fig1_leadership_turnover.png
│   ├── fig2_period_networks.png
│   ├── fig3_network_structure.png
│   ├── fig4_marginal_effects.png
│   ├── fig5_robustness_forest.png
│   ├── fig6_model_diagnostics.png
│   └── supplementary/
│       ├── figS1_composition_replication.png
│       ├── figS2_network_expansion_overview.png
│       ├── figS3_giant_component_sensitivity.png
│       └── figS4_principal_model_effects.png
└── docs/
    ├── DATA_DICTIONARY.md
    ├── REPRODUCIBILITY.md
    └── SEARCH_PROVENANCE.md
```

---

## Quick Start: Re-estimating All Longitudinal Models

Anyone cloning this repository can immediately re-run all primary and initial-archive regressions (and verify giant-component sensitivity metrics and leadership transitions) directly against `data/anonymized/` without needing raw Scopus or Web of Science licenses:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 1. Re-estimate the primary reduced models (principal_reduced/)
python code/03_estimate_models.py --drop-team

# 2. Re-estimate the archived initial collinearity models (initial_collinearity_archive/)
python code/03_estimate_models.py

# 3. Verify giant-component structural sensitivity metrics (with vs. without 264-author paper)
python code/04_mega_team_sensitivity.py

# 4. Regenerate leadership transition summary and principal H1/H2 forest plot
python code/05_generate_summary_figures.py
```

For full end-to-end reconstruction from licensed Scopus/Web of Science exports and BibFusion v1.0.0 (including compiling `code/brandes.cpp` with `g++ -O3 -std=c++17`), see [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md).

---

## Data Privacy, Licensing & Non-Redistribution Statement

To honor publisher licensing terms and protect individual privacy in accordance with the manuscript's **Statement of data consent**:

1. **No Raw Database Redistribution:** Raw bibliographic exports from Scopus (`scopus.csv`), Web of Science Core Collection (`wos.txt`), SCImago (`scimago.csv`), and raw BibFusion intermediate tables (`All_*.csv`) are **excluded** from this public repository. Cryptographic SHA-256 checksums are archived in [outputs/audit/source_checksums_sha256.json](outputs/audit/source_checksums_sha256.json).
2. **Strict Author Anonymization:** All released author-period panels and co-authorship node/edge tables identify nodes **solely by deterministic anonymous integer codes (`1..9893`)** generated via a salted SHA-256 permutation of BibFusion `PersonID` tokens. All author names (`name`, `Label`), `NAME:`/`ORCID:` tokens, document-title/author crosswalks, and GEXF files are omitted from public release.
3. **Scopus-Derived Replication Transparency:** The Scopus-derived longitudinal sensitivity checks summarized in [data/aggregated/scopus_replication_coverage.csv](data/aggregated/scopus_replication_coverage.csv), [data/aggregated/scopus_replication_robustness.csv](data/aggregated/scopus_replication_robustness.csv), Figures 2–6, and Supplementary Figure S1 are archived as manuscript-reported aggregated outputs. Full independent re-execution from raw exports is governed by [docs/SEARCH_PROVENANCE.md](docs/SEARCH_PROVENANCE.md) and [data/raw/README.md](data/raw/README.md).

---

## Computational Environment

Two recorded execution environments produced the archived outputs:

- **Stage 1 (BibFusion Harmonization — October 9, 2026):** `BibFusion 1.0.0` (git rev `ffda6561f812a2645c9fb234fa0536a798d694e3`), `Python 3.13.16`, `pandas 2.2.3`, `numpy 2.1.3`, `requests 2.32.4`, `rapidfuzz 3.14.6`.
- **Stages 2–4 (Network Construction, Betweenness, Panel & Econometrics — October 25, 2026):** `Python 3.12.14`, `numpy 2.3.5`, `pandas 2.2.3`, `scipy 1.17.0`, `statsmodels 0.15.0`, `patsy 1.0.3`, `matplotlib 3.10.8`, compiled C++17 binary from [code/brandes.cpp](code/brandes.cpp) (`g++ -O3`).

---

## Citation & License

- **Code (`code/`):** Licensed under the [MIT License](LICENSE).
- **Aggregated Data, Anonymized Panels, Outputs & Figures:** Licensed under **Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)** in alignment with *Pro-Metrics* publishing terms.
- See [CITATION.cff](CITATION.cff) for structured citation metadata (author list and DOI to be finalized upon manuscript acceptance).
