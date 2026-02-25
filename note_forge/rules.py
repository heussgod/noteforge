from __future__ import annotations

from datetime import datetime, timezone

from .models import ClaimPacket, EvidencePacket, Refusal

CLAIM_EVIDENCE_METRIC = {
    "elevated_hr": {"hr_bpm"},
    "fever_present": {"temp_c"},
    "hypoxemia_possible": {"spo2_pct"},
}


def _find_packet(
    evidence_packets: list[EvidencePacket], *, metric: str, aggregation_method: str
) -> EvidencePacket | None:
    for packet in evidence_packets:
        if packet.metric == metric and packet.aggregation_method == aggregation_method:
            return packet
    return None


def _build_claim(
    *,
    claim_id: str,
    claim_type: str,
    sentence_template: str,
    evidence_packet_ids: list[str],
    created_at: datetime,
) -> ClaimPacket:
    return ClaimPacket(
        claim_id=claim_id,
        claim_type=claim_type,
        allowed_sentence_template=sentence_template,
        evidence_packet_ids=evidence_packet_ids,
        created_at=created_at,
    )


def _build_refusal(
    *,
    refusal_id: str,
    claim_type: str,
    reason: str,
    suggested_next_evidence: str,
    required_data_description: str,
    evidence_packet_ids: list[str] | None = None,
) -> Refusal:
    return Refusal(
        refusal_id=refusal_id,
        claim_type=claim_type,
        reason=reason,
        suggested_next_evidence=suggested_next_evidence,
        required_data_description=required_data_description,
        evidence_packet_ids=evidence_packet_ids or [],
    )


def apply_claim_rules(
    evidence_packets: list[EvidencePacket],
    *,
    include_spo2_rule: bool = True,
    hr_window_minutes: int = 15,
    temp_window_hours: int = 4,
    spo2_window_minutes: int = 5,
) -> tuple[list[ClaimPacket], list[Refusal]]:
    created_at = datetime.now(timezone.utc)
    claims: list[ClaimPacket] = []
    refusals: list[Refusal] = []

    hr_packet = _find_packet(evidence_packets, metric="hr_bpm", aggregation_method="mean")
    if hr_packet and hr_packet.aggregated_value is not None and hr_packet.n_samples >= 3 and hr_packet.aggregated_value >= 100.0:
        claims.append(
            _build_claim(
                claim_id="CLAIM_ELEVATED_HR_001",
                claim_type="elevated_hr",
                sentence_template=f"Heart rate elevated in last {hr_window_minutes} minutes.",
                evidence_packet_ids=[hr_packet.packet_id],
                created_at=created_at,
            )
        )
    else:
        if hr_packet is None:
            reason = "No heart rate evidence packet was available."
            evidence_ids: list[str] = []
        else:
            conditions = []
            if hr_packet.aggregated_value is None:
                conditions.append("mean HR missing")
            elif hr_packet.aggregated_value < 100.0:
                conditions.append(f"mean HR {hr_packet.aggregated_value:.1f} bpm < 100 bpm")
            if hr_packet.n_samples < 3:
                conditions.append(f"n_samples {hr_packet.n_samples} < 3")
            reason = "; ".join(conditions) if conditions else "Conditions for elevated HR were not met."
            evidence_ids = [hr_packet.packet_id]
        refusals.append(
            _build_refusal(
                refusal_id="REFUSAL_ELEVATED_HR_001",
                claim_type="elevated_hr",
                reason=reason,
                suggested_next_evidence=f"Add >=3 hr_bpm readings within the last {hr_window_minutes} minutes.",
                required_data_description=(
                    f">=3 hr_bpm readings in last {hr_window_minutes} minutes with mean >= 100 bpm."
                ),
                evidence_packet_ids=evidence_ids,
            )
        )

    temp_packet = _find_packet(evidence_packets, metric="temp_c", aggregation_method="max")
    if temp_packet and temp_packet.aggregated_value is not None and temp_packet.aggregated_value >= 38.0:
        claims.append(
            _build_claim(
                claim_id="CLAIM_FEVER_PRESENT_001",
                claim_type="fever_present",
                sentence_template=f"Fever present within last {temp_window_hours} hours.",
                evidence_packet_ids=[temp_packet.packet_id],
                created_at=created_at,
            )
        )
    else:
        if temp_packet is None:
            reason = "No temperature evidence packet was available."
            evidence_ids = []
        else:
            if temp_packet.aggregated_value is None:
                reason = "No valid temperature values were available in the last 4 hours."
            else:
                reason = f"max temperature {temp_packet.aggregated_value:.1f} C < 38.0 C"
            evidence_ids = [temp_packet.packet_id]
        refusals.append(
            _build_refusal(
                refusal_id="REFUSAL_FEVER_PRESENT_001",
                claim_type="fever_present",
                reason=reason,
                suggested_next_evidence=f"Add at least one temp_c measurement within the last {temp_window_hours} hours.",
                required_data_description=(
                    f">=1 temp_c reading in last {temp_window_hours} hours with value >= 38.0 C."
                ),
                evidence_packet_ids=evidence_ids,
            )
        )

    if include_spo2_rule:
        spo2_packet = _find_packet(evidence_packets, metric="spo2_pct", aggregation_method="mean")
        if (
            spo2_packet
            and spo2_packet.aggregated_value is not None
            and spo2_packet.n_samples >= 3
            and spo2_packet.aggregated_value < 92.0
        ):
            claims.append(
                _build_claim(
                    claim_id="CLAIM_HYPOXEMIA_POSSIBLE_001",
                    claim_type="hypoxemia_possible",
                    sentence_template=f"Possible hypoxemia in last {spo2_window_minutes} minutes.",
                    evidence_packet_ids=[spo2_packet.packet_id],
                    created_at=created_at,
                )
            )
        else:
            if spo2_packet is None:
                reason = "No SpO2 evidence packet was available."
                evidence_ids = []
            else:
                conditions = []
                if spo2_packet.aggregated_value is None:
                    conditions.append("mean SpO2 missing")
                elif spo2_packet.aggregated_value >= 92.0:
                    conditions.append(f"mean SpO2 {spo2_packet.aggregated_value:.1f}% >= 92%")
                if spo2_packet.n_samples < 3:
                    conditions.append(f"n_samples {spo2_packet.n_samples} < 3")
                reason = "; ".join(conditions) if conditions else "Conditions for hypoxemia rule were not met."
                evidence_ids = [spo2_packet.packet_id]
            refusals.append(
                _build_refusal(
                    refusal_id="REFUSAL_HYPOXEMIA_POSSIBLE_001",
                    claim_type="hypoxemia_possible",
                    reason=reason,
                    suggested_next_evidence=f"Add >=3 spo2_pct readings in the last {spo2_window_minutes} minutes.",
                    required_data_description=(
                        f">=3 spo2_pct readings in last {spo2_window_minutes} minutes with mean < 92%."
                    ),
                    evidence_packet_ids=evidence_ids,
                )
            )

    return claims, refusals
