from __future__ import annotations

from datetime import timedelta
from typing import Literal

import pandas as pd

from .models import EvidencePacket

AggregationMethod = Literal["mean", "max", "latest"]

EXPECTED_UNITS: dict[str, set[str]] = {
    "hr_bpm": {"bpm"},
    "temp_c": {"c", "degc", "celsius", "°c"},
    "spo2_pct": {"%", "pct", "percent"},
}

CANONICAL_UNITS: dict[str, str] = {
    "hr_bpm": "bpm",
    "temp_c": "C",
    "spo2_pct": "%",
}


def _normalize_unit(unit: str) -> str:
    return str(unit).strip().lower()


def _reference_time(raw_df: pd.DataFrame) -> pd.Timestamp:
    if raw_df.empty:
        return pd.Timestamp.now(tz="UTC")
    ref_time = raw_df["timestamp"].max()
    if ref_time.tzinfo is None:
        return ref_time.tz_localize("UTC")
    return ref_time


def _window_slice(raw_df: pd.DataFrame, metric: str, window_start: pd.Timestamp, window_end: pd.Timestamp) -> pd.DataFrame:
    return (
        raw_df[
            (raw_df["metric"] == metric)
            & (raw_df["timestamp"] >= window_start)
            & (raw_df["timestamp"] <= window_end)
        ]
        .copy()
        .sort_values(["timestamp", "raw_row_id"])
    )


def _compute_confidence(
    metric_window_rows: pd.DataFrame,
    valid_rows: pd.DataFrame,
    expected_units: set[str],
    window_seconds: float,
) -> float:
    total_rows = len(metric_window_rows)
    n_samples = len(valid_rows)
    if n_samples == 0:
        return 0.0

    sample_score = min(1.0, n_samples / 5.0)
    missing_ratio = (total_rows - n_samples) / total_rows if total_rows else 0.0

    if expected_units and total_rows:
        weird_unit_rows = metric_window_rows[
            metric_window_rows["unit_norm"].ne("") & ~metric_window_rows["unit_norm"].isin(expected_units)
        ]
        weird_unit_ratio = len(weird_unit_rows) / total_rows
    else:
        weird_unit_ratio = 0.0

    gap_penalty = 0.0
    if n_samples > 1 and window_seconds > 0:
        ts_series = valid_rows["timestamp"].sort_values()
        max_gap = ts_series.diff().dt.total_seconds().dropna().max()
        if pd.notna(max_gap):
            gap_penalty = min(0.3, (float(max_gap) / window_seconds) * 0.3)

    cleanliness_penalty = 0.5 * missing_ratio + 0.3 * weird_unit_ratio + gap_penalty
    confidence = sample_score * max(0.0, 1.0 - cleanliness_penalty)
    return round(max(0.0, min(1.0, confidence)), 4)


def _aggregate_value(valid_rows: pd.DataFrame, method: AggregationMethod) -> float | None:
    if valid_rows.empty:
        return None
    if method == "mean":
        return float(valid_rows["value"].mean())
    if method == "max":
        return float(valid_rows["value"].max())
    if method == "latest":
        latest_row = valid_rows.sort_values("timestamp").iloc[-1]
        return float(latest_row["value"])
    raise ValueError(f"Unsupported aggregation method: {method}")


def _build_packet(
    raw_df: pd.DataFrame,
    *,
    packet_id: str,
    metric: str,
    window: timedelta,
    aggregation_method: AggregationMethod,
    reference_time: pd.Timestamp,
) -> EvidencePacket:
    window_start = reference_time - window
    metric_window_rows = _window_slice(raw_df, metric, window_start, reference_time)
    metric_window_rows["unit_norm"] = metric_window_rows["unit"].apply(_normalize_unit)

    expected_units = EXPECTED_UNITS.get(metric, set())
    numeric_rows = metric_window_rows[metric_window_rows["value"].notna()].copy()
    valid_rows = numeric_rows
    if expected_units:
        valid_rows = numeric_rows[numeric_rows["unit_norm"].isin(expected_units)].copy()

    aggregated_value = _aggregate_value(valid_rows, aggregation_method)
    confidence = _compute_confidence(
        metric_window_rows=metric_window_rows,
        valid_rows=valid_rows,
        expected_units=expected_units,
        window_seconds=window.total_seconds(),
    )
    canonical_unit = CANONICAL_UNITS.get(metric, "")

    return EvidencePacket(
        packet_id=packet_id,
        metric=metric,
        time_window_start=window_start.to_pydatetime(),
        time_window_end=reference_time.to_pydatetime(),
        aggregated_value=aggregated_value,
        unit=canonical_unit,
        n_samples=int(len(valid_rows)),
        confidence_score=confidence,
        provenance_raw_row_ids=valid_rows["raw_row_id"].tolist(),
        aggregation_method=aggregation_method,
    )


def build_evidence_packets(
    raw_df: pd.DataFrame,
    *,
    hr_window_minutes: int = 15,
    temp_window_hours: int = 4,
    spo2_window_minutes: int = 5,
    include_spo2: bool = True,
) -> list[EvidencePacket]:
    if raw_df.empty:
        return []

    reference_time = _reference_time(raw_df)
    packets: list[EvidencePacket] = []

    packets.append(
        _build_packet(
            raw_df,
            packet_id="PACKET_HR_001",
            metric="hr_bpm",
            window=timedelta(minutes=hr_window_minutes),
            aggregation_method="mean",
            reference_time=reference_time,
        )
    )
    packets.append(
        _build_packet(
            raw_df,
            packet_id="PACKET_TEMP_001",
            metric="temp_c",
            window=timedelta(hours=temp_window_hours),
            aggregation_method="max",
            reference_time=reference_time,
        )
    )
    if include_spo2:
        packets.append(
            _build_packet(
                raw_df,
                packet_id="PACKET_SPO2_001",
                metric="spo2_pct",
                window=timedelta(minutes=spo2_window_minutes),
                aggregation_method="mean",
                reference_time=reference_time,
            )
        )

    return packets
