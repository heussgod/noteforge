# NoteForge

NoteForge is a local proof-first demo app that generates a conservative clinical-style SOAP note from a CSV of device-like measurements.
Core guarantee: the note never states a fact unless it is linked to auditable evidence derived from CSV rows. If evidence is insufficient, the app emits explicit refusals and states what evidence is missing.

## Stack
- Python 3.11+
- Streamlit
- Pandas
- Altair
- Pydantic
- Pytest

## Quickstart
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install streamlit pandas altair pydantic pytest
streamlit run app.py
```

## Run Tests
```powershell
pytest
```

## CSV Spec
Required columns:
- `timestamp` (ISO 8601)
- `source_id` (string)
- `metric` (e.g. `hr_bpm`, `temp_c`, `spo2_pct`, `steps`)
- `value` (float)
- `unit` (string)

Optional columns are ignored safely.

Example:
```csv
timestamp,source_id,metric,value,unit
2026-01-15T08:00:00Z,wearable-01,hr_bpm,82,bpm
2026-01-15T08:03:00Z,wearable-01,hr_bpm,86,bpm
2026-01-15T09:45:00Z,patch-therm-01,temp_c,38.2,C
2026-01-15T09:46:00Z,pulse-ox-01,spo2_pct,91.4,%
```

## Proof-First Design
1. Ingest assigns a stable `raw_row_id` (`ROW_<index>_<hash>`) to each valid row.
2. Evidence packets aggregate windowed data and always store provenance row IDs.
3. Deterministic rules generate claim packets or refusals.
4. SOAP note sentences are constrained to claims/refusals only.
5. Evaluator verifies grounding links and metric compatibility, and fails unsupported output.

## Synthetic Data
Use the **Generate sample CSV** button in the sidebar to create `data/sample.csv` and auto-load it.
Generated sample includes:
- HR every 3 minutes for 2 hours (with an elevated period)
- Optional temperature reading
- Sporadic steps
- Optional SpO2 readings

## UI Sections
1. Timeline table + chart
2. Evidence packets
3. Claim packets + refusals
4. SOAP note
5. Evaluator metrics + pass/fail
6. Evidence drill-down by packet ID and raw provenance rows
