from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RawMeasurementRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_row_id: str
    timestamp: datetime
    source_id: str
    metric: str
    value: float | None = None
    unit: str


class EvidencePacket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    packet_id: str
    metric: str
    time_window_start: datetime
    time_window_end: datetime
    aggregated_value: float | None = None
    unit: str
    n_samples: int = Field(ge=0)
    confidence_score: float = Field(ge=0.0, le=1.0)
    provenance_raw_row_ids: list[str] = Field(default_factory=list)
    aggregation_method: str = "mean"


class ClaimPacket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str
    claim_type: str
    allowed_sentence_template: str
    evidence_packet_ids: list[str] = Field(default_factory=list)
    created_at: datetime


class Refusal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    refusal_id: str
    claim_type: str
    reason: str
    suggested_next_evidence: str
    required_data_description: str
    evidence_packet_ids: list[str] = Field(default_factory=list)


class SoapNote(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sections: dict[str, list[str]]
    text: str
    claim_section_map: dict[str, str]


class EvaluationMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grounded_sentence_rate: float = Field(ge=0.0, le=1.0)
    refusal_rate: float = Field(ge=0.0, le=1.0)
    missing_link_count: int = Field(ge=0)
    wrong_evidence_type_count: int = Field(ge=0)
    total_sentences: int = Field(ge=0)
    passed: bool


class PipelineConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hr_window_minutes: int = Field(default=15, ge=1, le=240)
    temp_window_hours: int = Field(default=4, ge=1, le=72)
    spo2_window_minutes: int = Field(default=5, ge=1, le=120)
    include_spo2_rule: bool = True
    expanded_wording: bool = False
