from __future__ import annotations

from hashlib import sha1
from pathlib import Path
from typing import IO

import pandas as pd

REQUIRED_COLUMNS = ["timestamp", "source_id", "metric", "value", "unit"]
OUTPUT_COLUMNS = ["raw_row_id", "timestamp", "source_id", "metric", "value", "unit"]


def _stable_raw_row_id(row_index: int, row: pd.Series) -> str:
    canonical = "|".join(str(row.get(col, "")) for col in REQUIRED_COLUMNS)
    digest = sha1(canonical.encode("utf-8")).hexdigest()[:12]
    return f"ROW_{row_index:06d}_{digest}"


def read_measurements_csv(csv_input: str | Path | IO[str] | IO[bytes]) -> pd.DataFrame:
    """Read and validate a measurement CSV with deterministic raw row IDs."""
    raw_df = pd.read_csv(csv_input)

    missing_columns = [column for column in REQUIRED_COLUMNS if column not in raw_df.columns]
    if missing_columns:
        missing_as_text = ", ".join(missing_columns)
        raise ValueError(f"Missing required CSV columns: {missing_as_text}")

    working = raw_df.copy()
    working["raw_row_id"] = [_stable_raw_row_id(i, row) for i, row in working.iterrows()]

    working["timestamp"] = pd.to_datetime(working["timestamp"], errors="coerce", utc=True)
    working["value"] = pd.to_numeric(working["value"], errors="coerce")
    working["source_id"] = working["source_id"].astype(str).str.strip()
    working["metric"] = working["metric"].astype(str).str.strip().str.lower()
    working["unit"] = working["unit"].astype(str).str.strip()

    valid = working[
        working["timestamp"].notna()
        & working["source_id"].ne("")
        & working["metric"].ne("")
    ].copy()

    valid = valid[OUTPUT_COLUMNS].sort_values(["timestamp", "raw_row_id"]).reset_index(drop=True)
    return valid
