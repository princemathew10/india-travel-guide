"""Reusable Plotly visualization builders for the India Travel Guide dashboard (Gen-Z palette)."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.data_loader import AGE_GROUP_COLS

COMMON_LAYOUT = dict(
    paper_bgcolor="rgba(255,255,255,0.82)",
    plot_bgcolor="rgba(248,247,255,0.72)",
    font=dict(family="Inter, sans-serif", color="#111827"),
    margin=dict(l=16, r=16, t=48, b=20),
)

GENZ_SCALE = ["#14B8A6", "#6366F1", "#EC4899", "#F43F5E"]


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
        color_continuous_scale=GENZ_SCALE,
    )
    fig.update_layout(**COMMON_LAYOUT, height=430, coloraxis_showscale=False, title_font_size=15)
    fig.update_traces(hovertemplate="%{y}: <b>%{x:,.2f}</b><extra></extra>")
    return fig


def official_age_benchmark_chart(official_age_df: pd.DataFrame) -> go.Figure:
    if official_age_df.empty:
        return go.Figure()
    latest = official_age_df.sort_values("year").iloc[-1]
    yr = int(latest["year"])
    bands = [
        "Kids (Gen Alpha)",
        "Gen Z",
        "Young Millennials",
        "Core Millennials",
        "Gen X",
        "Young Boomers",
        "Seniors",
    ]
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
        title=f"Official MoT National Benchmark: {yr} Foreign Tourist Arrivals by Generation (%)",
        labels={"x": "Generation Cohort (MoT Brackets)", "y": "Share of FTAs (%)"},
        color=vals,
        color_continuous_scale=GENZ_SCALE,
        text=[f"{v:.1f}%" for v in vals],
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(**COMMON_LAYOUT, height=350, coloraxis_showscale=False, yaxis=dict(range=[0, max(vals) + 6]))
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
        color_continuous_scale="Purp",
        title="Category × Generation Share (%) [Estimated]",
        labels=dict(x="", y="", color="%"),
    )
    fig.update_xaxes(tickmode="array", tickvals=labels, ticktext=labels)
    fig.update_layout(**COMMON_LAYOUT, height=max(420, 32 * len(grouped) + 90), title_font_size=15)
    return fig


def age_destination_heatmap(df: pd.DataFrame, sort_age_label: str = "Gen Z", top_n: int = 20) -> go.Figure:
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
        color_continuous_scale="Magenta",
        title=f"Top {len(mat)} for '{sort_age_label}' × Generation (%) [Estimated]",
        labels=dict(x="", y="", color="%"),
    )
    fig.update_xaxes(tickmode="array", tickvals=labels, ticktext=labels)
    fig.update_layout(**COMMON_LAYOUT, height=max(420, 26 * len(mat) + 100), title_font_size=15)
    return fig


def congestion_hourly_chart(forecast: dict[str, Any], place_name: str, date_label: str) -> go.Figure:
    """Render hourly 6 AM–11 PM modeled congestion bar chart with status colours."""
    hourly = forecast.get("hourly", [])
    if not hourly:
        return go.Figure()
    x_labels = [h["hour_label"] for h in hourly]
    y_vals = [h["score"] for h in hourly]
    colors = [h["color"] for h in hourly]
    statuses = [h["status"] for h in hourly]

    fig = go.Figure(
        data=[
            go.Bar(
                x=x_labels,
                y=y_vals,
                marker_color=colors,
                marker_line_width=0,
                text=[f"{v}" for v in y_vals],
                textposition="outside",
                textfont=dict(size=10, color="#334155"),
                customdata=statuses,
                hovertemplate="<b>%{x}</b><br>Congestion: %{y}/100 (%{customdata})<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        paper_bgcolor="rgba(255,255,255,0.88)",
        plot_bgcolor="rgba(248,247,255,0.72)",
        font=dict(family="Inter, sans-serif", color="#111827"),
        margin=dict(l=16, r=16, t=48, b=28),
        title=f"Hourly Congestion Forecast — {place_name} ({date_label})",
        title_font_size=15,
        yaxis=dict(title="Index (0–100)", range=[0, 110], gridcolor="rgba(124,58,237,0.08)"),
        xaxis=dict(title="", tickangle=-30),
        height=310,
        bargap=0.22,
    )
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
            marker_color="#6366F1",
            hovertemplate="%{x} Min: <b>₹%{y:,.0f}</b><extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="High Estimate (₹)",
            x=cats,
            y=maxs,
            marker_color="#EC4899",
            hovertemplate="%{x} Max: <b>₹%{y:,.0f}</b><extra></extra>",
        )
    )
    fig.update_layout(
        paper_bgcolor="rgba(255,255,255,0.85)",
        plot_bgcolor="rgba(248,247,255,0.72)",
        font=dict(family="Inter, sans-serif", color="#111827"),
        margin=dict(l=16, r=16, t=48, b=52),
        barmode="group",
        title="Cost Range by Bucket (Total INR)",
        title_font_size=15,
        yaxis_title="Amount (₹ INR)",
        height=370,
        legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5),
    )
    return fig
