from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from note_forge.evaluator import UnsupportedClaimError, evaluate_note
from note_forge.models import ClaimPacket, EvidencePacket


def _evidence(packet_id: str, metric: str) -> EvidencePacket:
    now = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    return EvidencePacket(
        packet_id=packet_id,
        metric=metric,
        time_window_start=now - timedelta(minutes=15),
        time_window_end=now,
        aggregated_value=101.0,
        unit="unit",
        n_samples=3,
        confidence_score=1.0,
        provenance_raw_row_ids=["ROW_1", "ROW_2", "ROW_3"],
        aggregation_method="mean",
    )


def _claim() -> ClaimPacket:
    return ClaimPacket(
        claim_id="CLAIM_ELEVATED_HR_001",
        claim_type="elevated_hr",
        allowed_sentence_template="Heart rate elevated in last 15 minutes.",
        evidence_packet_ids=["PACKET_HR_001"],
        created_at=datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc),
    )


def test_evaluator_detects_missing_evidence_references() -> None:
    note = "Objective:\nHeart rate elevated in last 15 minutes."
    metrics = evaluate_note(note, [_claim()], [], [_evidence("PACKET_HR_001", "hr_bpm")])
    assert metrics.missing_link_count >= 1
    assert metrics.passed is False


def test_evaluator_detects_wrong_evidence_type() -> None:
    note = "Objective:\nHeart rate elevated in last 15 minutes. [evidence: PACKET_TEMP_001]"
    metrics = evaluate_note(
        note,
        [_claim()],
        [],
        [
            _evidence("PACKET_HR_001", "hr_bpm"),
            _evidence("PACKET_TEMP_001", "temp_c"),
        ],
    )
    assert metrics.wrong_evidence_type_count == 1
    assert metrics.passed is False


def test_evaluator_raises_on_unsupported_claim_sentence() -> None:
    note = "Objective:\nBlood pressure unstable in the latest window. [evidence: PACKET_HR_001]"
    with pytest.raises(UnsupportedClaimError):
        evaluate_note(note, [_claim()], [], [_evidence("PACKET_HR_001", "hr_bpm")])
