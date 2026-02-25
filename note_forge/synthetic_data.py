from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd


def generate_sample_dataframe(
    *,
    include_temperature: bool = True,
    temperature_c: float = 38.2,
    include_spo2: bool = True,
    start_time: datetime | None = None,
    seed: int = 7,
) -> pd.DataFrame:
    rng = random.Random(seed)
    base_time = start_time or datetime(2026, 1, 15, 8, 0, tzinfo=timezone.utc)

    records: list[dict[str, object]] = []

    for idx in range(40):
        ts = base_time + timedelta(minutes=3 * idx)
        if 20 <= idx < 30:
            hr_value = 104 + rng.uniform(-3.0, 3.0)
        else:
            hr_value = 82 + rng.uniform(-4.0, 4.0)
        records.append(
            {
                "timestamp": ts,
                "source_id": "wearable-01",
                "metric": "hr_bpm",
                "value": round(hr_value, 1),
                "unit": "bpm",
            }
        )

    if include_temperature:
        records.append(
            {
                "timestamp": base_time + timedelta(hours=1, minutes=45),
                "source_id": "patch-therm-01",
                "metric": "temp_c",
                "value": round(float(temperature_c), 1),
                "unit": "C",
            }
        )

    for minute_offset in [15, 47, 78, 110]:
        records.append(
            {
                "timestamp": base_time + timedelta(minutes=minute_offset),
                "source_id": "wearable-01",
                "metric": "steps",
                "value": float(rng.randint(10, 120)),
                "unit": "steps",
            }
        )

    if include_spo2:
        for idx in range(10):
            ts = base_time + timedelta(hours=1, minutes=30 + (idx * 2))
            if 3 <= idx <= 7:
                spo2_value = 90.8 + rng.uniform(-1.0, 1.0)
            else:
                spo2_value = 95.2 + rng.uniform(-1.0, 1.0)
            records.append(
                {
                    "timestamp": ts,
                    "source_id": "pulse-ox-01",
                    "metric": "spo2_pct",
                    "value": round(spo2_value, 1),
                    "unit": "%",
                }
            )

    df = pd.DataFrame(records).sort_values("timestamp").reset_index(drop=True)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return df


def generate_sample_csv(
    output_path: str | Path = "data/sample.csv",
    *,
    include_temperature: bool = True,
    temperature_c: float = 38.2,
    include_spo2: bool = True,
) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sample_df = generate_sample_dataframe(
        include_temperature=include_temperature,
        temperature_c=temperature_c,
        include_spo2=include_spo2,
    )
    sample_df.to_csv(path, index=False)
    return path
