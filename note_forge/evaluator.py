from __future__ import annotations

import re

from .models import ClaimPacket, EvaluationMetrics, EvidencePacket, Refusal
from .rules import CLAIM_EVIDENCE_METRIC

HEADER_LINES = {"Subjective:", "Objective:", "Assessment:", "Plan:"}
EVIDENCE_PATTERN = re.compile(r"\[evidence:\s*([^\]]+)\]")


class UnsupportedClaimError(RuntimeError):
    """Raised when note text includes a sentence not supported by claim packets."""


def split_note_sentences(note_text: str) -> list[str]:
    sentences: list[str] = []
    for raw_line in note_text.splitlines():
        line = raw_line.strip()
        if not line or line in HEADER_LINES:
            continue
        if line.startswith("Refusal:"):
            sentences.append(line)
            continue
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z])", line)
        for part in parts:
            sentence = part.strip()
            if sentence:
                sentences.append(sentence)
    return sentences


def _extract_evidence_ids(sentence: str) -> list[str]:
    evidence_ids: list[str] = []
    for match in EVIDENCE_PATTERN.finditer(sentence):
        ids_blob = match.group(1)
        for packet_id in ids_blob.split(","):
            cleaned = packet_id.strip()
            if cleaned:
                evidence_ids.append(cleaned)
    return evidence_ids


def evaluate_note(
    note_text: str,
    claims: list[ClaimPacket],
    refusals: list[Refusal],
    evidence_packets: list[EvidencePacket],
) -> EvaluationMetrics:
    del refusals

    sentences = split_note_sentences(note_text)
    total = len(sentences)
    if total == 0:
        return EvaluationMetrics(
            grounded_sentence_rate=0.0,
            refusal_rate=0.0,
            missing_link_count=0,
            wrong_evidence_type_count=0,
            total_sentences=0,
            passed=False,
        )

    claims_by_template = {claim.allowed_sentence_template: claim for claim in claims}
    evidence_by_id = {packet.packet_id: packet for packet in evidence_packets}

    refusal_count = 0
    grounded_count = 0
    missing_link_count = 0
    wrong_evidence_type_count = 0

    for sentence in sentences:
        if sentence.startswith("Refusal:"):
            refusal_count += 1
            refusal_evidence_ids = _extract_evidence_ids(sentence)
            missing_refusal_ids = [packet_id for packet_id in refusal_evidence_ids if packet_id not in evidence_by_id]
            missing_link_count += len(missing_refusal_ids)
            grounded_count += 1
            continue

        evidence_ids = _extract_evidence_ids(sentence)
        if not evidence_ids:
            missing_link_count += 1
        existing_ids = [packet_id for packet_id in evidence_ids if packet_id in evidence_by_id]
        missing_ids = [packet_id for packet_id in evidence_ids if packet_id not in evidence_by_id]
        missing_link_count += len(missing_ids)

        if existing_ids:
            grounded_count += 1

        matched_claim = None
        for template, claim in claims_by_template.items():
            if sentence.startswith(template):
                matched_claim = claim
                break

        if matched_claim is None:
            raise UnsupportedClaimError(f"Unsupported claim sentence detected: {sentence}")

        compatible_metrics = CLAIM_EVIDENCE_METRIC.get(matched_claim.claim_type, set())
        if compatible_metrics:
            has_compatible = any(evidence_by_id[packet_id].metric in compatible_metrics for packet_id in existing_ids)
            if not has_compatible:
                wrong_evidence_type_count += 1

    grounded_sentence_rate = grounded_count / total
    refusal_rate = refusal_count / total
    passed = missing_link_count == 0 and wrong_evidence_type_count == 0

    return EvaluationMetrics(
        grounded_sentence_rate=round(grounded_sentence_rate, 4),
        refusal_rate=round(refusal_rate, 4),
        missing_link_count=missing_link_count,
        wrong_evidence_type_count=wrong_evidence_type_count,
        total_sentences=total,
        passed=passed,
    )
