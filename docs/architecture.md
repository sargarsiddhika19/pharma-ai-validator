# Architecture

The app uses ordinary Python functions in one process. A reviewer controls what goes into a run. A language model may propose claim rows or explain wording. Only Python sets comparison statuses.

```mermaid
flowchart TD
  A[Examples or CSV] --> C[Editable claim rows]
  B[Paste draft] --> D{AI enabled?}
  D -->|Yes| E[Extract and check quotes]
  D -->|No| F[One row per line]
  F --> C
  E --> C
  C --> G{Route confirmed fields}
  G --> H[Product records]
  G --> I[Trial records]
  G --> J[Sales controls and math]
  G --> K[Manual review]
  H --> L[Compare values]
  I --> L
  J --> L
  L -->|Exception| K
  L -->|Match| M[Record outcome]
  K --> M
  M --> N[Workbook and history]
```

## Read the project in this order

| File | What it owns |
|---|---|
| app.py | Six Streamlit views, selected run and review state |
| config/settings.py | File paths, CSV reader, environment settings |
| config/validation_rules.json | Source requirements, threshold, exceptions and network limits |
| data/raw/sample_claims.csv | A small draft that includes deliberate mistakes |
| data/raw/drug_reference.csv and trial_reference.csv | Dated evidence, source tier, locator, URL and original source ID |
| data/raw/market_sales.csv and market_controls.csv | Fictional sales plus control totals, market definition, row counts and units |
| src/claim_extractor.py | Optional structured model output, verbatim quote checks, manual input and wording notes |
| prompts/ | Extraction instructions and separate wording prompt |
| src/claim_router.py | Maps known fields to product, registry or arithmetic checks |
| src/fda_service.py | Original approval actions and label candidates |
| src/clinical_trials_service.py | Registry phase, overall status, title, sponsor and start date |
| src/math_validator.py | Reconciliation, share, total, growth, CAGR and alerts |
| src/validation_engine.py | Scoped evidence selection, decisions, exceptions and reviewer changes |
| src/report_generator.py | Append-only event CSV and three-sheet Excel download |
| src/evaluation.py | Structured regression suite and manual extraction coverage |
| data/evaluation/test_claims.csv | Separate labelled examples with expected statuses |
| tests/ | Unit tests, simulated service responses and Streamlit journeys for claim and presentation checks |
| .streamlit/config.toml | Local address, appearance and usage statistics settings |

## State and versioning

The in-memory result has one row per claim and a run ID. Human actions change separate decision fields. The CSV records the initial run and later actions as additional rows. For a final count, use the last event per run ID and claim ID. Never count historical events as unique claims. The local CSV is editable, has no access controls and does not replace a validated audit system. Do not expose the app as a shared service.

A local source update changes future runs. Keep its locator, source ID and version in the reference data. Re-run the tests and record any intentional changes. The application reads raw data on a new run. Restart after changing configuration.


## PowerPoint workflow

The PowerPoint tab in app.py calls src/ppt_extractor.py for files, shapes, tables, cached series, OCR and images. src/ppt_validator.py keeps slide and shape IDs separate from model output, then sends confirmed rows to the same validation engine. src/evidence_search.py provides optional PubMed search. src/ppt_annotator.py marks a copy and appends notes. src/report_generator.py records locations and slide totals. src/demo_deck.py generates a reproducible test presentation in memory. See [PowerPoint review](powerpoint.md).
