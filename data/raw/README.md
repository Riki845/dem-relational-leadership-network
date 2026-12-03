# Raw Licensed Bibliographic Inputs (Not Redistributed)

Raw bibliographic exports from **Scopus** (Elsevier) and **Web of Science Core Collection** (Clarivate), along with SCImago journal metrics and intermediate BibFusion tables (`All_*.csv`), are **intentionally excluded** from this public repository to comply with database licensing restrictions and protect author privacy.

## Expected Filenames for End-to-End Reconstruction

If you hold institutional access to Scopus and Web of Science Core Collection and wish to reconstruct the harmonized tables from scratch:

1. Export the core corpus records into this directory (`data/raw/`):
   - `scopus.csv` (230 core corpus records in the archived October 9, 2026 extraction)
   - `wos.txt` (200 Web of Science Core Collection records in tab-delimited format)
   - `scimago.csv` (SCImago journal ranking snapshot matching the extraction year)
2. Harmonize `scopus.csv` and `wos.txt` using **BibFusion v1.0.0** (git revision `ffda6561f812a2645c9fb234fa0536a798d694e3`), placing the generated `All_*.csv` tables inside `data/raw/bibfusion/`.
3. Verify table dimensions against [outputs/audit/bibfusion_table_summary.csv](../../outputs/audit/bibfusion_table_summary.csv) and cryptographic SHA-256 digests against [outputs/audit/source_checksums_sha256.json](../../outputs/audit/source_checksums_sha256.json).
4. Execute the anonymized network and panel builders:

```bash
python code/01_build_network.py --input data/raw/bibfusion --output outputs/network_build --anonymize
python code/02_prepare_panel.py --bibfusion-dir data/raw/bibfusion --nodes-csv outputs/network_build/data/nodes_expanded_network.csv --output data/anonymized --anonymize
```

See [docs/SEARCH_PROVENANCE.md](../../docs/SEARCH_PROVENANCE.md) for full details on corpus retrieval, duplicate removal (53 duplicates removed -> 377 verified unique core documents), and archived Boolean query history.
