from __future__ import annotations

import pandas as pd

from note_forge.evidence import build_evidence_packets


def test_evidence_packet_has_expected_samples_and_provenance() -> None:
    df = pd.DataFrame(
        [
            {"raw_row_id": "ROW_A", "timestamp": "2026-01-01T10:00:00Z", "source_id": "d1", "metric": "hr_bpm", "value": 101, "unit": "bpm"},
            {"raw_row_id": "ROW_B", "timestamp": "2026-01-01T10:03:00Z", "source_id": "d1", "metric": "hr_bpm", "value": 103, "unit": "bpm"},
            {"raw_row_id": "ROW_C", "timestamp": "2026-01-01T10:06:00Z", "source_id": "d1", "metric": "hr_bpm", "value": 105, "unit": "bpm"},
            {"raw_row_id": "ROW_D", "timestamp": "2026-01-01T10:09:00Z", "source_id": "d1", "metric": "hr_bpm", "value": 110, "unit": "beats/min"},
            {"raw_row_id": "ROW_E", "timestamp": "2026-01-01T10:10:00Z", "source_id": "d1", "metric": "temp_c", "value": 37.8, "unit": "C"},
        ]
    )
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)

    packets = build_evidence_packets(df, hr_window_minutes=15, temp_window_hours=4, include_spo2=False)
    hr_packet = next(packet for packet in packets if packet.metric == "hr_bpm")

    assert hr_packet.n_samples == 3
    assert hr_packet.provenance_raw_row_ids == ["ROW_A", "ROW_B", "ROW_C"]
    assert round(hr_packet.aggregated_value or 0.0, 2) == 103.0
