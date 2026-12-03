# Reproducibility Protocol

This document details how to verify all statistical results from the committed anonymized data (**Track A**) and how to reconstruct the entire pipeline from raw licensed exports (**Track B**).

---

## Track A: Instant Statistical Verification (No Raw Licenses Required)

All longitudinal regressions, structural sensitivity metrics, and leadership transition tables can be reproduced directly from `data/anonymized/`:

### 1. Environment Setup
```bash
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

Pinned package versions from the verified execution environment ([outputs/audit/software_versions_longitudinal.json](../outputs/audit/software_versions_longitudinal.json)):
- Python `3.12.14`
- `numpy == 2.3.5`, `pandas == 2.2.3`, `scipy == 1.17.0`
- `statsmodels == 0.15.0`, `patsy == 1.0.3`, `matplotlib == 3.10.8`

### 2. Run Commands
```bash
# Primary reduced models reported in Tables 2 and 3 (outputs/models/principal_reduced/)
python code/03_estimate_models.py --drop-team

# Archived initial models with log(1 + mean_team) (outputs/models/initial_collinearity_archive/)
python code/03_estimate_models.py

# Giant-component topology comparison (complete vs. excluding 264-author paper)
python code/04_mega_team_sensitivity.py

# Leadership turnover table & H1/H2 principal effects forest plot
python code/05_generate_summary_figures.py
```

---

## Track B: Full End-to-End Pipeline from Licensed Exports

Full reconstruction from Scopus and Web of Science requires institutional subscriptions and a C++17 compiler (`g++`).

1. **Bibliographic Retrieval & BibFusion Harmonization:**
   - Place licensed `scopus.csv` (230 records), `wos.txt` (200 records), and `scimago.csv` in `data/raw/`.
   - Run **BibFusion v1.0.0** (git rev `ffda6561f812a2645c9fb234fa0536a798d694e3`, `Python 3.13.16`) to produce the 7 harmonized tables in `data/raw/bibfusion/` (dimensions archived in `outputs/audit/bibfusion_table_summary.csv`).
2. **Co-authorship Network Construction:**
   ```bash
   python code/01_build_network.py --input data/raw/bibfusion --output outputs/network_build --anonymize
   ```
   - Outputs `nodes_expanded_network.csv` (`28,170` identifiers; `9,893` in component 1) and `edges_expanded_network.csv` (`92,700` links; `65,376` inside the giant component).
3. **Exact Betweenness Centrality & Longitudinal Panel Construction:**
   ```bash
   python code/02_prepare_panel.py \
     --bibfusion-dir data/raw/bibfusion \
     --nodes-csv outputs/network_build/data/nodes_expanded_network.csv \
     --output data/anonymized \
     --anonymize
   ```
   - Compiles [code/brandes.cpp](../code/brandes.cpp) with `g++ -O3 -std=c++17`, verifies normalization on 3-node path (`[0, 1, 0]`) and triangle (`[0, 0, 0]`) unit tests, resolves `5,318` unambiguously dated giant-component documents (`1` undated document excluded; `26` partial-year 2026 documents excluded from `2017–2025` windows), and writes the anonymized complete and sensitivity panels (`6,681` and `6,426` rows).
4. **Statistical Estimation:** Run Track A steps above.

---

## Methodological & Optimization Verification Notes

1. **Collinearity Reduction (`initial_collinearity_archive/` → `principal_reduced/`):**
   - The initial specification included `log(1 + mean_team)`, which caused severe multicollinearity with `log(1 + degree)` (`VIF = 87.04` and `82.29` in H1; `VIF = 81.49` and `62.79` in H2).
   - Dropping the redundant `log_mean_team` term yields `principal_reduced/`, reducing every variance inflation factor to $\text{VIF} \le 2.83$ (complete table in [outputs/models/principal_reduced/collinearity.csv](../outputs/models/principal_reduced/collinearity.csv)).
2. **Negative Binomial Initialization & Convergence Check:**
   - Default unconstrained starting values failed during initial development; therefore `03_estimate_models.py` initializes `smf.negativebinomial` from a `NegativeBinomial(alpha=1)` GLM fit plus `alpha_0 = 2.0` and checks convergence under alternate initialization (`alpha_0 = 5.0`), confirming `|delta beta| < 8e-5` and max average gradient `< 6e-6` ([outputs/audit/optimization_verification.json](../outputs/audit/optimization_verification.json)).
3. **Scopus-Derived Robustness Replication (Manuscript Tables 4–5 & Figures 2–6 / S1):**
   - The manuscript's internal sensitivity replication on the Scopus-derived sub-corpus (`2,992` giant-component identifiers; `109` core [3.6%]; `9,264` links) tested Poisson QML, team size $\ge 25$ exclusions, binary logistic entry, core $\times$ betweenness interactions, and $B = 200$ cluster bootstraps alongside alternative top-5% and top-20% leadership thresholds. Aggregated results are archived in [data/aggregated/scopus_replication_coverage.csv](../data/aggregated/scopus_replication_coverage.csv) and [data/aggregated/scopus_replication_robustness.csv](../data/aggregated/scopus_replication_robustness.csv).

---

## Archival Spanish-to-English File Crosswalk

During refactoring for public English release, internal Spanish working files were mapped as follows (mathematical content and model outputs remain identical):

| Archived Internal Filename | Public Repository Path |
| :--- | :--- |
| `construir_red.py` | `code/01_build_network.py` |
| `preparar_panel.py` | `code/02_prepare_panel.py` |
| `estimar_modelos.py` | `code/03_estimate_models.py` |
| `comparar.py` | `code/04_mega_team_sensitivity.py` |
| `generar_informe.py` | `code/05_generate_summary_figures.py` |
| `modelos_reducidos/` | `outputs/models/principal_reduced/` |
| `modelos/` | `outputs/models/initial_collinearity_archive/` |
| `panel_autor_periodo.csv` | `data/anonymized/panel_author_period_complete.csv` (anonymized) |
| `panel_autor_periodo_sin_documento.csv` | `data/anonymized/panel_author_period_no_mega_team.csv` (anonymized) |
| `Resultados_principales.csv` | `outputs/models/principal_reduced/main_results.csv` |
| `comparacion_metricas.csv` / `resultados.json` | `data/aggregated/giant_component_comparison.csv` / `*_summary.json` |
