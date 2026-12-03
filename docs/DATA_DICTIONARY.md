# Data Dictionary

This dictionary defines all variables contained in the anonymized panel and network files ([data/anonymized/](../data/anonymized/)), aggregated tables ([data/aggregated/](../data/aggregated/)), and model outputs ([outputs/models/](../outputs/models/)).

---

## 1. Anonymization Convention

- `node_id` (integer `1..9893`): Anonymous sequential node identifier assigned by sorting all `9,893` BibFusion `PersonID` tokens in the complete giant component (`component_rank == 1`) by `SHA-256("DEM-A13-ANON-v1|" + PersonID)` and numbering them `1..9893`.
- Because BibFusion disambiguates author profiles algorithmically without manual homonym auditing, `node_id` corresponds to **algorithmic BibFusion author identifiers** rather than manually verified human individuals.
- All personal names (`name`, `Label`), raw `PersonID` strings (`NAME:...`, `ORCID:...`), OpenAlex author IDs, and document-title/author lists are strictly omitted.

---

## 2. Anonymized Longitudinal Panels (`panel_author_period_*.csv`)

Files:
- `data/anonymized/panel_author_period_complete.csv` (`6,681` rows; `5,845` unique `node_id`; two transitions)
- `data/anonymized/panel_author_period_no_mega_team.csv` (`6,426` rows; `5,591` unique `node_id`; excludes `doi:10.1186/s13017-021-00389-6`)

| Column | Type | Definition |
| :--- | :--- | :--- |
| `node_id` | int | Deterministic anonymous numeric author identifier (`1..9893`). |
| `is_core` | bool | `True` if the identifier authored at least one core corpus document (`n = 400` in giant component); `False` if incorporated solely via cited references. |
| `start` | int | Baseline triennial window start year (`2017` or `2020`). |
| `end` | int | Baseline triennial window end year (`2019` or `2022`). |
| `period` | str | Baseline triennium label (`2017-2019` or `2020-2022`). |
| `pubs` | int | Distinct dated documents attributed to the identifier within `period`. |
| `degree` | int | Distinct co-author identifiers connected to `node_id` within `period`. |
| `betweenness` | float | Exact unweighted normalized shortest-path betweenness centrality within the `period` snapshot (`brandes.cpp`), normalized by $(n - 1)(n - 2)$ over active nodes in `period` (isolated/disconnected nodes included as `0.0`). |
| `repeat_share` | float | Share of `period` co-authors with $\ge 2$ shared documents during `period` (`0.0` if `degree == 0`). |
| `mean_team` | float | Mean number of identified authors across the identifier's documents in `period` (including ego). |
| `tenure` | int | Observed seniority proxy: `end - first_observed_year + 1`, where `first_observed_year` spans pre-2017 reference history in the giant component (`1956–2025`). Represents observed dataset span, not full career age. |
| `leader` | bool | Operational structural-brokerage leadership status: `betweenness > 0` AND `betweenness >= 90th percentile` among active nodes in `period` (ties above cutoff included). |
| `has_collaborators` | bool | `True` if `degree > 0` in `period`. |
| `next_period` | str | Non-overlapping subsequent triennium (`2020-2022` or `2023-2025`) used exclusively for outcome measurement. |
| `new_collaborators` | int | **H1 outcome:** count of distinct co-author identifiers in `next_period` with whom `node_id` had **no** prior observed co-authorship up through `end`. |
| `next_active` | bool | `True` if `node_id` authored at least one document observed in `next_period`. |
| `retained_leader` | bool | **H2 outcome:** `leader AND next_leader`. Hypothesis H2 is estimated exclusively on rows where `leader == True`. |
| `next_leader` | bool | `True` if `node_id` meets the `leader` criterion in `next_period`. |

---

## 3. Triennial Cross-Sectional Indicators (`period_indicators_*.csv`)

Files:
- `data/anonymized/period_indicators_complete.csv` (`8,653` rows across `2017-2019`, `2020-2022`, `2023-2025`)
- `data/anonymized/period_indicators_no_mega_team.csv` (`8,398` rows across the three triennia)

Contains the same baseline node/period columns (`node_id` through `has_collaborators`) for all three triennial snapshots, including the terminal `2023-2025` window used to derive `next_active` and `next_leader` outcomes for `2020-2022`.

---

## 4. Anonymized Giant-Component Network Tables

### Nodes (`giant_component_nodes_*.csv`)
- `giant_component_nodes_complete.csv` (`9,893` rows)
- `giant_component_nodes_no_mega_team.csv` (`9,637` rows)

| Column | Type | Definition |
| :--- | :--- | :--- |
| `node_id` | int | Deterministic anonymous numeric identifier (`1..9893`). |
| `is_core` | bool | `True` if linked to at least one core corpus document. |
| `publications` | int | Total resolved documents in the cumulative expanded network. |
| `core_publications` | int | Resolved core corpus documents attributed to the identifier. |
| `degree` | int | Cumulative distinct co-author identifiers. |
| `strength` | int | Sum of integer co-authorship edge weights (`publications` shared per dyad). |
| `component_rank` | int | Connected component rank ordered by descending size (`1` = giant component). |
| `component_size` | int | Node count in the identifier's connected component (`9,893` or `9,637`). |

### Edges (`giant_component_edges_*.csv`)
- `giant_component_edges_complete.csv` (`65,376` undirected dyads)
- `giant_component_edges_no_mega_team.csv` (`30,656` undirected dyads)

| Column | Type | Definition |
| :--- | :--- | :--- |
| `source_id`, `target_id` | int | Anonymous endpoint identifiers canonicalized with `source_id < target_id`. |
| `weight` | int | Total co-authored documents linking `source_id` and `target_id`. |
| `core_weight` | int | Core corpus co-authored documents linking the dyad. |
| `reference_weight` | int | Cited-reference co-authored documents linking the dyad. |
| `fractional_weight` | float | Fractional co-authorship weight summing $1 / (k_d - 1)$ across shared documents $d$ of team size $k_d$. |

---

## 5. Model Output Files (`outputs/models/`)

Both `principal_reduced/` (primary specification) and `initial_collinearity_archive/` contain:

- `coefficients.csv`: Regression estimates (`beta`), author-clustered robust standard errors (`se_cluster_author`), nominal Wald `p`-values, exponentiated incidence rate ratios / odds ratios (`ratio`), and 95% confidence bounds (`ci_low`, `ci_high`).
- `diagnostics.csv`: Sample sizes, unique author clusters, positive outcome counts, estimated NB2 overdispersion $\alpha$, convergence flag, design matrix SVD condition number, Pearson dispersion, outcome mean/variance, observed vs. predicted zero fractions.
- `adjusted_contrasts.csv`: Sample-averaged marginal predictions contrasting baseline `betweenness = 0` vs. 90th percentile (H1) and `repeat_share = 0.0` vs. `0.5` (H2).
- `collinearity.csv`: Variance Inflation Factors (VIFs) confirming reduction from `log_degree` (`87.04`) / `log_mean_team` (`82.29`) in the initial archive to $\le 2.83$ across all terms in `principal_reduced/`.
- `betweenness_scale.json`: Anchored standardization parameters (`mean = 0.17944792620225247`, `sd = 0.6932305839065888`) for $\ln(1 + 10{,}000 \times \text{betweenness})$.
- `H1_complete.txt`, `H1_no_mega_team.txt`, `H2_complete.txt`, `H2_no_mega_team.txt`: Full raw `statsmodels` regression summary tables.
