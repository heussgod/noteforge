from __future__ import annotations

from datetime import datetime, timedelta, timezone

from note_forge.models import EvidencePacket
from note_forge.rules import apply_claim_rules


def _packet(
    packet_id: str,
    metric: str,
    aggregation_method: str,
    aggregated_value: float | None,
    n_samples: int,
) -> EvidencePacket:
    now = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    return EvidencePacket(
        packet_id=packet_id,
        metric=metric,
        time_window_start=now - timedelta(minutes=15),
        time_window_end=now,
        aggregated_value=aggregated_value,
        unit="unit",
        n_samples=n_samples,
        confidence_score=0.9,
        provenance_raw_row_ids=["ROW_1", "ROW_2", "ROW_3"][:n_samples],
        aggregation_method=aggregation_method,
    )


def test_rules_generate_hr_claim_and_fever_refusal() -> None:
    evidence_packets = [
        _packet("PACKET_HR_001", "hr_bpm", "mean", 104.2, 4),
        _packet("PACKET_TEMP_001", "temp_c", "max", 37.2, 1),
    ]

    claims, refusals = apply_claim_rules(evidence_packets, include_spo2_rule=False)
    claim_types = {claim.claim_type for claim in claims}
    refusal_types = {refusal.claim_type for refusal in refusals}

    assert "elevated_hr" in claim_types
    assert "fever_present" in refusal_types


def test_rules_generate_refusal_when_hr_insufficient() -> None:
    evidence_packets = [
        _packet("PACKET_HR_001", "hr_bpm", "mean", 95.0, 2),
        _packet("PACKET_TEMP_001", "temp_c", "max", 38.3, 1),
    ]

    claims, refusals = apply_claim_rules(evidence_packets, include_spo2_rule=False)
    claim_types = {claim.claim_type for claim in claims}
    refusal_types = {refusal.claim_type for refusal in refusals}

    assert "fever_present" in claim_types
    assert "elevated_hr" in refusal_types
