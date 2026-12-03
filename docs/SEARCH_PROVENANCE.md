# Bibliographic Search Provenance & Audit

This file documents the search, deduplication, and provenance trail underlying the 377-document core corpus.

---

## 1. Final October 9, 2026 Core Corpus (Used in All Published Analyses)

As recorded in the BibFusion execution configuration ([outputs/audit/bibfusion_config.json](../outputs/audit/bibfusion_config.json)), raw database exports were prepared and processed on **October 9, 2026**:

| Source Database | Raw Exported Records | Publication Window | Document Types | Languages |
| :--- | :---: | :---: | :--- | :--- |
| **Scopus** (`scopus.csv`) | 230 | 2016–2026 | Articles (216), Reviews (14) | English (215), Spanish (15) |
| **Web of Science Core Collection** (`wos.txt`) | 200 | 2016–2026 | Articles (173), Early-Access Articles (14), Reviews (10), Early-Access Reviews (1), Editorial Material (2) | English (190), Spanish (6), Portuguese (3), French (1) |
| **Combined Raw Total** | **430** | 2016–2026 | — | — |
| **Duplicates Removed** | **53** | — | — | — |
| **Verified Core Corpus** | **377** | 2016–2026 | — | — |

- Cryptographic SHA-256 checksums for the licensed raw input exports (`scopus.csv`, `wos.txt`, `scimago.csv`) are archived in [outputs/audit/source_checksums_sha256.json](../outputs/audit/source_checksums_sha256.json).
- **Provenance limitation disclosed transparently:** While the October 9, 2026 raw exports, hashes, and BibFusion logs were archived verbatim, the exact verbatim Boolean query string entered into the Scopus and Web of Science web interfaces on October 9, 2026 was not archived as a separate text file alongside the exports.

---

## 2. Archived September 18, 2026 Pilot Search Queries (Methodological Reference)

For transparency, the project documentation preserves the earlier **September 18, 2026** title-only pilot search queries (`TI`/`TITLE`, 2015–2025, which retrieved `381` Scopus records and `348` WoS records, sharing `99` overlapping DOIs with the final October Scopus export), as well as the initial `TITLE-ABS-KEY` draft specification:

### Scopus Title-Only Pilot Query (September 18, 2026)
```text
TITLE (
  "digital entrepreneurial marketing"
  OR "digital marketing"
  OR "online marketing"
  OR "internet marketing"
  OR "electronic marketing"
  OR "e-marketing"
  OR "social media marketing"
  OR "mobile marketing"
  OR "digital branding"
  OR "online branding"
  OR "digital customer engagement"
  OR "online customer acquisition"
  OR (
    ( digital* OR online OR internet OR "social media" OR "social networking site*"
      OR "e-commerce" OR ecommerce OR "electronic commerce" OR "social commerce"
      OR "mobile commerce" OR omnichannel )
    AND
    ( marketing OR branding OR advertis* OR "customer acquisition"
      OR "customer engagement" OR "customer relationship*" OR "customer retention"
      OR "word of mouth" OR eWOM )
  )
)
AND TITLE (
  entrepreneur* OR startup* OR "start-up*" OR "new venture*" OR "young firm*"
  OR "small business*" OR "small firm*" OR "small enterprise*" OR "medium enterprise*"
  OR "medium-sized enterprise*" OR "medium-sized business*" OR "small and medium*"
  OR SME OR SMEs OR MSME OR MSMEs
  OR microenterprise* OR "micro-enterprise*" OR microbusiness* OR "micro-business*"
)
AND ( DOCTYPE ( ar ) OR DOCTYPE ( re ) )
AND PUBYEAR > 2014 AND PUBYEAR < 2026
```

### Web of Science Title-Only Pilot Query (September 18, 2026)
```text
TI=(
  "digital entrepreneurial marketing"
  OR "digital marketing"
  OR "online marketing"
  OR "internet marketing"
  OR "electronic marketing"
  OR "e-marketing"
  OR "social media marketing"
  OR "mobile marketing"
  OR "digital branding"
  OR "online branding"
  OR "digital customer engagement"
  OR "online customer acquisition"
  OR (
    ( digital* OR online OR internet OR "social media" OR "social networking site*"
      OR "e-commerce" OR ecommerce OR "electronic commerce" OR "social commerce"
      OR "mobile commerce" OR omnichannel )
    AND
    ( marketing OR branding OR advertis* OR "customer acquisition"
      OR "customer engagement" OR "customer relationship*" OR "customer retention"
      OR "word of mouth" OR eWOM )
  )
)
AND TI=(
  entrepreneur* OR startup* OR "start-up*" OR "new venture*" OR "young firm*"
  OR "small business*" OR "small firm*" OR "small enterprise*" OR "medium enterprise*"
  OR "medium-sized enterprise*" OR "medium-sized business*" OR "small and medium*"
  OR SME OR SMEs OR MSME OR MSMEs
  OR microenterprise* OR "micro-enterprise*" OR microbusiness* OR "micro-business*"
)
AND DT=(Article OR Review)
AND PY=(2015-2025)
```

---

## 3. Temporal Filtering in Longitudinal Panels

Within the `9,893`-node complete giant component (`5,319` linked core + cited-reference documents):
- `1` historical document lacked an unambiguous single publication year (`undated_or_conflicting = 1`) and was excluded from period assignment.
- `26` partial-year 2026 documents inside the giant component (`45` across the full core corpus) were excluded from predictor and outcome construction so that all statistical contrasts rely strictly on three equal, non-overlapping full triennial windows: **2017–2019**, **2020–2022**, and **2023–2025**.
- Earlier resolved reference documents (`1956–2016`) are retained solely to establish prior co-authorship history and observed seniority (`tenure`).
