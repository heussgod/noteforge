from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from note_forge.evaluator import UnsupportedClaimError, evaluate_note
from note_forge.evidence import build_evidence_packets
from note_forge.ingest import read_measurements_csv
from note_forge.rules import apply_claim_rules
from note_forge.soap import build_soap_note, extract_evidence_ids
from note_forge.synthetic_data import generate_sample_csv
from note_forge.timeline import build_timeline_chart, build_timeline_table

st.set_page_config(page_title="NoteForge", layout="wide")

st.title("NoteForge")
st.warning("Educational demo - not for clinical use.")

with st.sidebar:
    st.header("Input")
    uploaded_file = st.file_uploader("Upload CSV", type=["csv"])

    st.subheader("Rule Windows")
    hr_window_minutes = int(st.number_input("HR window (minutes)", min_value=5, max_value=120, value=15, step=1))
    temp_window_hours = int(st.number_input("Temperature window (hours)", min_value=1, max_value=24, value=4, step=1))
    include_spo2_rule = st.checkbox("Include SpO2 rule", value=True)
    narrative_wording = st.checkbox("Expanded wording (optional)", value=False)

    st.subheader("Synthetic Data")
    include_temp_reading = st.checkbox("Include temperature reading", value=True)
    configured_temperature_c = st.number_input(
        "Temperature value (C)",
        min_value=34.0,
        max_value=41.5,
        value=38.2,
        step=0.1,
    )
    include_spo2_measurements = st.checkbox("Include SpO2 readings", value=True)

    if st.button("Generate sample CSV"):
        sample_path = generate_sample_csv(
            output_path="data/sample.csv",
            include_temperature=include_temp_reading,
            temperature_c=float(configured_temperature_c),
            include_spo2=include_spo2_measurements,
        )
        st.session_state["sample_csv_path"] = str(sample_path)
        st.success(f"Generated: {sample_path}")

csv_source: object | None = None
source_label = ""
if uploaded_file is not None:
    csv_source = uploaded_file
    source_label = "Uploaded CSV"
else:
    sample_path_raw = st.session_state.get("sample_csv_path")
    if sample_path_raw:
        sample_path = Path(sample_path_raw)
        if sample_path.exists():
            csv_source = sample_path
            source_label = f"Sample CSV ({sample_path})"
    else:
        default_sample_path = Path("data/sample.csv")
        if default_sample_path.exists():
            csv_source = default_sample_path
            source_label = f"Default sample CSV ({default_sample_path})"

if csv_source is None:
    st.info("Upload a CSV or click 'Generate sample CSV' to begin.")
    st.stop()

try:
    raw_df = read_measurements_csv(csv_source)
except Exception as exc:
    st.error(f"Could not ingest CSV: {exc}")
    st.stop()

if raw_df.empty:
    st.error("No valid rows were found after parsing. Check timestamp/value formatting.")
    st.stop()

st.caption(f"Data source: {source_label} | Parsed rows: {len(raw_df)}")

timeline_df = build_timeline_table(raw_df)
timeline_chart = build_timeline_chart(raw_df)
evidence_packets = build_evidence_packets(
    raw_df,
    hr_window_minutes=hr_window_minutes,
    temp_window_hours=temp_window_hours,
    include_spo2=include_spo2_rule,
)
claim_packets, refusals = apply_claim_rules(
    evidence_packets,
    include_spo2_rule=include_spo2_rule,
    hr_window_minutes=hr_window_minutes,
    temp_window_hours=temp_window_hours,
    spo2_window_minutes=5,
)
soap_note = build_soap_note(
    claim_packets,
    refusals,
    expanded_wording=narrative_wording,
)

st.header("1) Timeline")
st.dataframe(timeline_df, width="stretch")
st.altair_chart(timeline_chart, use_container_width=True)

st.header("2) Evidence Packets")
if evidence_packets:
    evidence_rows = []
    for packet in evidence_packets:
        row = packet.model_dump(mode="json")
        row["provenance_raw_row_ids"] = ", ".join(packet.provenance_raw_row_ids)
        evidence_rows.append(row)
    st.dataframe(pd.DataFrame(evidence_rows), width="stretch")
else:
    st.info("No evidence packets were created.")

st.header("3) Claim Packets + Refusals")
claims_col, refusals_col = st.columns(2)
with claims_col:
    st.subheader("Claim Packets")
    if claim_packets:
        st.dataframe(
            pd.DataFrame([claim.model_dump(mode="json") for claim in claim_packets]),
            width="stretch",
        )
    else:
        st.info("No claims generated.")
with refusals_col:
    st.subheader("Refusals")
    if refusals:
        st.dataframe(
            pd.DataFrame([refusal.model_dump(mode="json") for refusal in refusals]),
            width="stretch",
        )
    else:
        st.info("No refusals.")

st.header("4) SOAP Note")
st.code(soap_note.text)

note_evidence_ids = extract_evidence_ids(soap_note.text)
if note_evidence_ids:
    st.caption("Evidence IDs from the note (click to select for drill-down):")
    button_columns = st.columns(min(4, len(note_evidence_ids)))
    for idx, packet_id in enumerate(note_evidence_ids):
        with button_columns[idx % len(button_columns)]:
            if st.button(packet_id, key=f"evidence_button_{packet_id}"):
                st.session_state["selected_packet_id"] = packet_id

st.header("5) Evaluator Results")
try:
    metrics = evaluate_note(soap_note.text, claim_packets, refusals, evidence_packets)
except UnsupportedClaimError:
    st.error("FAILED: unsupported claim")
    metrics = None

if metrics is not None:
    if metrics.passed:
        st.success("PASSED: note sentences are grounded to valid evidence.")
    else:
        st.error("FAILED: grounding checks did not pass.")
    st.json(metrics.model_dump())

st.header("Evidence Drill-Down")
packet_map = {packet.packet_id: packet for packet in evidence_packets}
if not packet_map:
    st.info("No evidence packets available for drill-down.")
    st.stop()

available_packet_ids = sorted(packet_map.keys())
default_packet = st.session_state.get("selected_packet_id", available_packet_ids[0])
if default_packet not in available_packet_ids:
    default_packet = available_packet_ids[0]

selected_packet_id = st.selectbox(
    "Select evidence packet",
    available_packet_ids,
    index=available_packet_ids.index(default_packet),
)
st.session_state["selected_packet_id"] = selected_packet_id

selected_packet = packet_map[selected_packet_id]
st.subheader(f"Packet: {selected_packet_id}")
st.json(selected_packet.model_dump(mode="json"))

provenance_ids = set(selected_packet.provenance_raw_row_ids)
if provenance_ids:
    contributing_rows = (
        raw_df[raw_df["raw_row_id"].isin(provenance_ids)]
        .sort_values(["timestamp", "raw_row_id"])
        .reset_index(drop=True)
    )
    st.subheader("Contributing Raw Rows")
    st.dataframe(contributing_rows, width="stretch")
else:
    st.info("No provenance rows were used in this packet.")
