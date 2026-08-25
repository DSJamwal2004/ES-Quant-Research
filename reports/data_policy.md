# Data Policy — Raw Data Handling

## Version

- Document version: 1.0.0
- Stage: 0–1

---

## Purpose

This document defines the mandatory rules governing raw data handling in the ES-Quant-Research project. These rules protect data provenance, ensure reproducibility, and prevent accidental corruption or misuse of commercial datasets.

All contributors and automated processes must follow this policy.

---

## Rule 1 — Raw Data is Immutable

> **Raw vendor files must never be modified in place.**

Once a file is written to `data/raw/`, it must remain byte-for-byte identical to what was delivered by the vendor.

- Do not rename raw files
- Do not reformat or re-encode raw files
- Do not edit values inside raw files
- Do not compress or decompress in place
- Do not overwrite raw files without incrementing the version/date suffix

If a vendor delivers a corrected dataset, store the new file alongside the original with a distinct date suffix in the filename. Both versions must be retained.

---

## Rule 2 — Processed Datasets are Derived Artifacts

> **data/processed/ must always be reproducible from data/raw/.**

Every dataset in `data/processed/` is produced by a documented, version-controlled transformation script. These transformations must be:

- **Idempotent** — running the script twice produces identical output
- **Documented** — the transformation code is in `src/data/`
- **Logged** — the transformation run date is recorded in a sidecar metadata file

If `data/processed/` is deleted, it must be fully reconstructable from `data/raw/` by running the ingestion pipeline.

---

## Rule 3 — Commercial Data Must Not Be Committed

> **data/raw/ is listed in .gitignore and must never be committed to version control.**

Reasons:
- Commercial data licensing prohibits redistribution
- Large binary files should not live in git
- Credentials embedded in filenames must not be exposed

The `.gitignore` rules covering this:
```
data/raw/
data/private/
*.key
*.pem
credentials/
secrets/
```

To share datasets between researchers:
- Use a private cloud storage bucket (S3, GCS, or Azure Blob)
- Use a data catalogue with access controls
- Never email or commit raw data

---

## Rule 4 — Source Metadata Must Be Recorded

> **Every downloaded dataset must have a sidecar metadata file.**

When downloading a dataset, record a `.yaml` sidecar file alongside the raw data:

```
data/raw/firstrate/
├── ES_daily_2000_2024.csv
└── ES_daily_2000_2024.yaml  ← sidecar metadata
```

See `reports/dataset_metadata_template.yaml` for the required fields.

---

## Rule 5 — Download Date Must Be Recorded

> **The download timestamp must be captured at the moment of download.**

Vendor data may be silently revised between downloads. Without a recorded download date, it is impossible to audit which data vintage was used in research.

The download date is stored in:
1. The sidecar metadata `.yaml` file
2. The `ValidationReport.metadata` dict after ingestion

Format: ISO 8601 UTC — e.g. `2024-01-15T14:32:00Z`

---

## Rule 6 — Transformations Must Be Reproducible

> **Every step that transforms data must be deterministic and documented.**

Requirements:
- All transformation code lives in `src/data/`
- All random seeds are fixed (if applicable)
- All intermediate results are written to `data/interim/` with version suffixes
- All final research datasets are written to `data/processed/` as Parquet

Do not perform ad-hoc data transformations in notebooks without subsequently extracting them into a proper module.

---

## Rule 7 — Checksums Must Be Verified

> **File integrity must be verified after download.**

Before ingesting any raw data file:
1. Compute SHA-256 checksum of the downloaded file
2. Record the checksum in the sidecar metadata YAML
3. On subsequent loads, re-verify the checksum before ingestion

This catches file corruption, incomplete downloads, and accidental modification.

---

## Rule 8 — Credentials Must Never Be in Source Code

> **API keys, tokens, and passwords are environment variables only.**

- Store credentials in `.env` (never committed — in `.gitignore`)
- Reference the `.env.example` template for required variables
- Never hardcode credentials in Python files, notebooks, YAML configs, or commit messages

Violation of this rule is grounds for immediate credential rotation.

---

## Rule 9 — Synthetic Data Must Be Clearly Labelled

> **Synthetic and fixture data must never be confused with real data.**

Synthetic test datasets (such as `tests/fixtures/synthetic_es_ohlcv.csv`) must:
- Live in `tests/fixtures/` — never in `data/`
- Be clearly named with "synthetic" or "fixture" in the filename
- Never appear in performance claims or research results
- Contain a comment or header documenting their synthetic nature

---

## Data Directory Map

```
data/
├── raw/             IMMUTABLE vendor files (gitignored)
│   ├── firstrate/   FirstRate raw downloads
│   └── databento/   Databento raw downloads
├── interim/         Intermediate processing steps (reproducible from raw)
├── processed/       Final research-ready Parquet datasets
└── external/        Reference data (contract specs, index constituents)
```

---

## Summary Checklist

| Rule | Check |
|---|---|
| Raw files unchanged | No edits to data/raw/ after download |
| Provenance recorded | Sidecar YAML exists for every download |
| Download date captured | ISO 8601 UTC timestamp in sidecar YAML |
| Checksum verified | SHA-256 stored and re-checked on load |
| Processed reproducible | Can rebuild data/processed/ from data/raw/ |
| No raw data committed | data/raw/ in .gitignore |
| No credentials in code | All API keys in .env only |
| Synthetic data labelled | fixtures only in tests/fixtures/ |

---

*This policy applies to all data processed within ES-Quant-Research regardless of source or format.*
