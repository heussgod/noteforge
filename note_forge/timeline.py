from __future__ import annotations

import altair as alt
import pandas as pd


def build_timeline_table(raw_df: pd.DataFrame) -> pd.DataFrame:
    if raw_df.empty:
        return raw_df.copy()
    ordered_columns = ["timestamp", "source_id", "metric", "value", "unit", "raw_row_id"]
    present_columns = [column for column in ordered_columns if column in raw_df.columns]
    return raw_df.sort_values(["timestamp", "metric", "raw_row_id"])[present_columns].reset_index(drop=True)


def build_timeline_chart(raw_df: pd.DataFrame) -> alt.Chart:
    chart_df = raw_df.dropna(subset=["timestamp", "value"]).copy()
    if chart_df.empty:
        chart_df = pd.DataFrame(
            {"timestamp": [], "value": [], "metric": [], "unit": [], "source_id": [], "raw_row_id": []}
        )

    return (
        alt.Chart(chart_df)
        .mark_line(point=True)
        .encode(
            x=alt.X("timestamp:T", title="Time"),
            y=alt.Y("value:Q", title="Metric Value"),
            color=alt.Color("metric:N", title="Metric"),
            tooltip=["timestamp:T", "metric:N", "value:Q", "unit:N", "source_id:N", "raw_row_id:N"],
        )
        .properties(height=320)
    )
