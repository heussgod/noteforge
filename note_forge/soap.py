from __future__ import annotations

import re

from .models import ClaimPacket, Refusal, SoapNote

CLAIM_TO_SOAP_SECTION = {
    "elevated_hr": "Objective",
    "fever_present": "Objective",
    "hypoxemia_possible": "Objective",
}

WORDING_SUFFIX = {
    "elevated_hr": "Pattern persisted through the configured window.",
    "fever_present": "Temperature threshold criterion was met.",
    "hypoxemia_possible": "Oxygenation trend meets the low-saturation rule.",
}

SECTION_ORDER = ["Subjective", "Objective", "Assessment", "Plan"]


def _render_claim_sentence(claim: ClaimPacket, expanded_wording: bool) -> str:
    sentence = claim.allowed_sentence_template
    if expanded_wording and claim.claim_type in WORDING_SUFFIX:
        sentence = f"{sentence} {WORDING_SUFFIX[claim.claim_type]}"
    evidence_ids = ", ".join(claim.evidence_packet_ids)
    return f"{sentence} [evidence: {evidence_ids}]"


def _render_refusal_assessment_sentence(refusal: Refusal) -> str:
    evidence_suffix = ""
    if refusal.evidence_packet_ids:
        evidence_suffix = f" [evidence: {', '.join(refusal.evidence_packet_ids)}]"
    return f"Refusal: {refusal.claim_type} not supported. Reason: {refusal.reason}.{evidence_suffix}"


def _render_refusal_plan_sentence(refusal: Refusal) -> str:
    return (
        f"Refusal: {refusal.claim_type} deferred. Needed: {refusal.required_data_description} "
        f"Next evidence: {refusal.suggested_next_evidence}."
    )


def build_soap_note(
    claims: list[ClaimPacket],
    refusals: list[Refusal],
    *,
    expanded_wording: bool = False,
) -> SoapNote:
    sections: dict[str, list[str]] = {name: [] for name in SECTION_ORDER}

    for claim in claims:
        section_name = CLAIM_TO_SOAP_SECTION.get(claim.claim_type, "Assessment")
        sections[section_name].append(
            _render_claim_sentence(claim, expanded_wording=expanded_wording)
        )

    for refusal in refusals:
        sections["Assessment"].append(_render_refusal_assessment_sentence(refusal))
        sections["Plan"].append(_render_refusal_plan_sentence(refusal))

    lines: list[str] = []
    for section_name in SECTION_ORDER:
        lines.append(f"{section_name}:")
        lines.extend(sections[section_name])
        lines.append("")

    note_text = "\n".join(lines).strip()
    return SoapNote(sections=sections, text=note_text, claim_section_map=CLAIM_TO_SOAP_SECTION)


def extract_evidence_ids(note_text: str) -> list[str]:
    evidence_ids: set[str] = set()
    for match in re.finditer(r"\[evidence:\s*([^\]]+)\]", note_text):
        raw_value = match.group(1)
        for packet_id in raw_value.split(","):
            packet_id = packet_id.strip()
            if packet_id:
                evidence_ids.add(packet_id)
    return sorted(evidence_ids)
