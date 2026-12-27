"""Reusable Plotly visualization builders for the India Travel Guide dashboard."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.data_loader import AGE_GROUP_COLS, get_monthly_footfall_col

COMMON_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(255,255,255,0.65)",
    font=dict(family="Inter, sans-serif", color="#1E293B"),
    margin=dict(l=16, r=16, t=44, b=16),
)


def state_official_tourism_chart(states_df: pd.DataFrame, metric: str = "dtv_2025", top_n: int = 15) -> go.Figure:
    col = metric if metric in states_df.columns else "dtv_2025"
    label = "2025 Domestic Visits (Crore)" if "dtv" in col else "2025 Foreign Visits (Lakh)"
    short_title = f"Top {top_n} States/UTs — 2025 {'DTV (Crore)' if 'dtv' in col else 'FTV (Lakh)'}"
    divisor = 1e7 if "dtv" in col else 1e5
    sub = states_df.sort_values(col, ascending=False).head(top_n).copy()
    sub["scaled"] = sub[col] / divisor
    sub = sub.sort_values("scaled", ascending=True)

    fig = px.bar(
        sub,
        x="scaled",
        y="state",
        orientation="h",
        title=short_title,
        labels={"scaled": label, "state": ""},
        color="scaled",
        color_continuous_scale=["#0F6E6E", "#F4A261", "#E05A2B"],
    )
    fig.update_layout(**COMMON_LAYOUT, height=430, coloraxis_showscale=False, title_font_size=15)
    fig.update_traces(hovertemplate="%{y}: <b>%{x:,.2f}</b><extra></extra>")
    return fig


def top_destinations_bar_chart(df: pd.DataFrame, month: str, top_n: int = 12) -> go.Figure:
    if df.empty:
        return go.Figure()
    ff_col = get_monthly_footfall_col(month)
    work = df.copy()
    work["official_sort"] = work["annual_visitors_official"].fillna(0)
    top = work.sort_values([ff_col, "official_sort", "name"], ascending=[False, False, True]).head(top_n).copy()
    top = top.sort_values([ff_col, "official_sort"], ascending=[True, True])
    top["label"] = top["name"].str.slice(0, 22) + " (" + top["state"].str.slice(0, 8) + ")"

    fig = px.bar(
        top,
        x=ff_col,
        y="label",
        orientation="h",
        color="footfall_status",
        color_discrete_map={"official": "#16A34A", "estimated": "#F59E0B"},
        title=f"Top {len(top)} Places in {month} (1–5)",
        labels={ff_col: "Footfall Level (1–5)", "label": "", "footfall_status": ""},
        hover_data={"name": True, "state": True, "category": True, "crowd_level": True, "label": False},
    )
    fig.update_layout(
        **COMMON_LAYOUT,
        height=max(360, 30 * len(top) + 100),
        xaxis=dict(range=[0, 5.4], dtick=1),
        title_font_size=15,
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1, title_text=""),
    )
    return fig


def official_age_benchmark_chart(official_age_df: pd.DataFrame) -> go.Figure:
    if official_age_df.empty:
        return go.Figure()
    latest = official_age_df.sort_values("year").iloc[-1]
    yr = int(latest["year"])
    bands = ["0–14 yrs", "15–24 yrs", "25–34 yrs", "35–44 yrs", "45–54 yrs", "55–64 yrs", "65+ yrs"]
    vals = [
        float(latest["age_0_14_pct"]),
        float(latest["age_15_24_pct"]),
        float(latest["age_25_34_pct"]),
        float(latest["age_35_44_pct"]),
        float(latest["age_45_54_pct"]),
        float(latest["age_55_64_pct"]),
        float(latest["age_65_plus_pct"]),
    ]
    fig = px.bar(
        x=bands,
        y=vals,
        title=f"Official MoT National Benchmark: {yr} Foreign Tourist Arrivals by Age Group (%)",
        labels={"x": "Age Bracket", "y": "Share of FTAs (%)"},
        color=vals,
        color_continuous_scale=["#0F6E6E", "#E9C46A", "#E05A2B"],
        text=[f"{v:.1f}%" for v in vals],
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(**COMMON_LAYOUT, height=340, coloraxis_showscale=False, yaxis=dict(range=[0, max(vals) + 6]))
    return fig


def age_category_heatmap(df: pd.DataFrame) -> go.Figure:
    if df.empty:
        return go.Figure()
    cols = list(AGE_GROUP_COLS.values())
    labels = list(AGE_GROUP_COLS.keys())
    grouped = df.groupby("category")[cols].mean().round(1)
    grouped.columns = labels
    grouped = grouped.sort_index()

    fig = px.imshow(
        grouped,
        text_auto=".1f",
        aspect="auto",
        color_continuous_scale="YlOrRd",
        title="Category × Age Group Share (%) [Estimated]",
        labels=dict(x="", y="", color="%"),
    )
    fig.update_xaxes(tickmode="array", tickvals=labels, ticktext=labels)
    fig.update_layout(**COMMON_LAYOUT, height=max(420, 32 * len(grouped) + 90), title_font_size=15)
    return fig


def age_destination_heatmap(df: pd.DataFrame, sort_age_label: str = "18-25", top_n: int = 20) -> go.Figure:
    if df.empty:
        return go.Figure()
    cols = list(AGE_GROUP_COLS.values())
    labels = list(AGE_GROUP_COLS.keys())
    sort_col = AGE_GROUP_COLS.get(sort_age_label, "age_18_25")
    sub = df.sort_values(sort_col, ascending=False).head(top_n).copy()
    sub["place_label"] = sub["name"].str.slice(0, 24)
    mat = sub.set_index("place_label")[cols].round(1)
    mat.columns = labels

    fig = px.imshow(
        mat,
        text_auto=".1f",
        aspect="auto",
        color_continuous_scale="Tealrose",
        title=f"Top {len(mat)} for '{sort_age_label}' × Age (%) [Estimated]",
        labels=dict(x="", y="", color="%"),
    )
    fig.update_xaxes(tickmode="array", tickvals=labels, ticktext=labels)
    fig.update_layout(**COMMON_LAYOUT, height=max(420, 26 * len(mat) + 100), title_font_size=15)
    return fig


def trip_cost_breakdown_chart(cost_breakdown: dict[str, Any]) -> go.Figure:
    buckets = [
        ("Transport", cost_breakdown["transport"]),
        ("Stay", cost_breakdown["stay"]),
        ("Food", cost_breakdown["food"]),
        ("Local Travel", cost_breakdown["local_travel"]),
        ("Activities", cost_breakdown["activities"]),
    ]
    cats = [b[0] for b in buckets]
    mins = [b[1]["min"] for b in buckets]
    maxs = [b[1]["max"] for b in buckets]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Low Estimate (₹)",
            x=cats,
            y=mins,
            marker_color="#0F6E6E",
            hovertemplate="%{x} Min: <b>₹%{y:,.0f}</b><extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="High Estimate (₹)",
            x=cats,
            y=maxs,
            marker_color="#E05A2B",
            hovertemplate="%{x} Max: <b>₹%{y:,.0f}</b><extra></extra>",
        )
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,0.65)",
        font=dict(family="Inter, sans-serif", color="#1E293B"),
        margin=dict(l=16, r=16, t=48, b=52),
        barmode="group",
        title="Cost Range by Bucket (Total INR)",
        title_font_size=15,
        yaxis_title="Amount (₹ INR)",
        height=370,
        legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5),
    )
    return fig
