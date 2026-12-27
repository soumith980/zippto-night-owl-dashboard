"""Plotly figure builders for the dashboard."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.styles import COLORS, style_figure


def day_night_donut(orders: pd.DataFrame) -> go.Figure:
    counts = orders["time_band"].value_counts().reindex(["Day", "Night"], fill_value=0)
    fig = go.Figure(
        go.Pie(
            labels=counts.index,
            values=counts.values,
            hole=0.66,
            sort=False,
            marker={"colors": [COLORS["day"], COLORS["night"]]},
            textinfo="label+percent",
            hovertemplate="%{label}: %{value:,} delivered orders (%{percent})<extra></extra>",
        )
    )
    fig.update_layout(showlegend=True)
    return style_figure(fig)


def contribution_bar(day_cm: float, night_cm: float) -> go.Figure:
    labels = ["Day", "Night"]
    values = [day_cm, night_cm]
    bar_colors = [
        COLORS["positive"] if np.isfinite(value) and value >= 0 else COLORS["negative"]
        for value in values
    ]
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            marker_color=bar_colors,
            text=[f"₹{value:,.2f}" if np.isfinite(value) else "—" for value in values],
            textposition="outside",
            hovertemplate="%{x}: ₹%{y:,.2f} per delivered order<extra></extra>",
        )
    )
    fig.update_yaxes(title_text="Contribution margin per order (₹)")
    fig.add_hline(y=0, line_color=COLORS["secondary_text"], line_dash="dash", line_width=1)
    return style_figure(fig)


def city_contribution_bar(city_margins: pd.DataFrame) -> go.Figure:
    margins = city_margins.assign(
        margin_status=np.where(
            city_margins["night_cm_per_order"].lt(0), "Negative", "Positive"
        )
    )
    fig = px.bar(
        margins,
        x="night_cm_per_order",
        y="city",
        orientation="h",
        color="margin_status",
        color_discrete_map={
            "Negative": COLORS["negative"],
            "Positive": COLORS["positive"],
        },
        custom_data=["night_orders"],
        labels={
            "night_cm_per_order": "Night contribution margin per order (₹)",
            "city": "City",
            "margin_status": "Margin status",
        },
    )
    fig.update_traces(
        hovertemplate=(
            "%{y}<br>Margin per night order: ₹%{x:,.2f}"
            "<br>Night delivered orders: %{customdata[0]:,}<extra></extra>"
        )
    )
    fig.update_layout(showlegend=False)
    fig.add_vline(x=0, line_color=COLORS["secondary_text"], line_dash="dash", line_width=1)
    fig.update_yaxes(
        categoryorder="array",
        categoryarray=city_margins["city"].tolist(),
        autorange="reversed",
    )
    return style_figure(fig, height=max(320, 90 + 56 * len(city_margins)))


def weekly_order_line(weekly: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for band, color in (("Day", COLORS["day"]), ("Night", COLORS["night"])):
        series = weekly.loc[weekly["time_band"].eq(band)]
        fig.add_trace(
            go.Scatter(
                x=series["week_start"],
                y=series["delivered_orders"],
                name=band,
                mode="lines+markers",
                line={"color": color, "width": 2.5},
                marker={"size": 6},
                hovertemplate="%{x|%d %b %Y}<br>%{y:,} delivered orders<extra>%{fullData.name}</extra>",
            )
        )
    fig.update_xaxes(title_text="Week starting")
    fig.update_yaxes(title_text="Delivered orders")
    return style_figure(fig)


def hourly_order_bar(hourly: pd.DataFrame) -> go.Figure:
    fig = px.bar(
        hourly,
        x="hour",
        y="delivered_orders",
        color="time_band",
        category_orders={"hour": list(range(24)), "time_band": ["Night", "Day"]},
        color_discrete_map={"Day": COLORS["day"], "Night": COLORS["night"]},
        labels={"hour": "Hour of day (IST)", "delivered_orders": "Delivered orders"},
        custom_data=["time_band"],
    )
    fig.update_traces(
        hovertemplate=(
            "%{x:02d}:00 IST<br>%{y:,} delivered orders"
            "<br>Period: %{customdata[0]}<extra></extra>"
        )
    )
    fig.update_xaxes(tickmode="linear", dtick=1)
    return style_figure(fig)


def on_time_bar(on_time_by_band: dict[str, int], delivered_by_band: dict[str, int]) -> go.Figure:
    bands = ["Day", "Night"]
    percentages = [
        on_time_by_band[band] / delivered_by_band[band] * 100
        if delivered_by_band[band]
        else np.nan
        for band in bands
    ]
    delayed = [100 - value if np.isfinite(value) else np.nan for value in percentages]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=bands,
            y=percentages,
            name="On time",
            marker_color=COLORS["positive"],
            text=[f"{value:.2f}%" if np.isfinite(value) else "—" for value in percentages],
            textposition="outside",
            hovertemplate="%{x}: %{y:.2f}% on time<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=bands,
            y=delayed,
            name="Outside promise",
            marker_color=COLORS["negative"],
            hovertemplate="%{x}: %{y:.2f}% outside promise<extra></extra>",
        )
    )
    fig.update_layout(barmode="group")
    fig.update_yaxes(title_text="Delivered orders (%)", range=[0, 105])
    return style_figure(fig)


def refund_rate_bar(refund_rates: dict[str, float]) -> go.Figure:
    bands = ["Day", "Night"]
    fig = go.Figure(
        go.Bar(
            x=bands,
            y=[refund_rates[band] for band in bands],
            marker_color=[COLORS["day"], COLORS["night"]],
            text=[
                f"{refund_rates[band]:.2f}%" if np.isfinite(refund_rates[band]) else "—"
                for band in bands
            ],
            textposition="outside",
            hovertemplate="%{x}: %{y:.2f}% refunded GMV / GMV<extra></extra>",
        )
    )
    fig.update_yaxes(title_text="Refunded GMV / GMV (%)", rangemode="tozero")
    return style_figure(fig)


def city_repeat_bar(city_repeats: pd.DataFrame) -> go.Figure:
    result = city_repeats.sort_values("repeat_rate_pct", ascending=True)
    fig = px.bar(
        result,
        x="repeat_rate_pct",
        y="city",
        orientation="h",
        color_discrete_sequence=[COLORS["teal"]],
        custom_data=["repeat_customers", "night_customers"],
        labels={"repeat_rate_pct": "Night repeat rate (%)", "city": "City"},
    )
    fig.update_traces(
        hovertemplate=(
            "%{y}<br>Repeat rate: %{x:.2f}%"
            "<br>Repeat customers: %{customdata[0]:,} / %{customdata[1]:,}<extra></extra>"
        )
    )
    fig.update_yaxes(
        categoryorder="array",
        categoryarray=result["city"].tolist(),
        autorange="reversed",
    )
    return style_figure(fig, height=max(320, 90 + 56 * len(result)))


def experiment_grouped_bars(metrics: pd.DataFrame) -> go.Figure:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    groups = metrics["experiment_group"].tolist()
    fig.add_trace(
        go.Bar(
            x=groups,
            y=metrics["assigned_users"],
            name="Assigned users",
            marker_color=COLORS["day"],
            hovertemplate="%{x}<br>Assigned users: %{y:,}<extra></extra>",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(
            x=groups,
            y=metrics["night_orders"],
            name="Night orders",
            marker_color=COLORS["night"],
            hovertemplate="%{x}<br>Night orders: %{y:,}<extra></extra>",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=groups,
            y=metrics["orders_per_assigned_user"],
            name="Night orders / assigned user",
            mode="lines+markers+text",
            line={"color": COLORS["teal"], "width": 2.5},
            marker={"size": 9, "symbol": "diamond"},
            text=[f"{value:.3f}" for value in metrics["orders_per_assigned_user"]],
            textposition="top center",
            hovertemplate="%{x}<br>Night orders per assigned user: %{y:.4f}<extra></extra>",
        ),
        secondary_y=True,
    )
    fig.update_layout(barmode="group")
    fig.update_xaxes(title_text="Experiment group")
    fig.update_yaxes(title_text="Assigned users / night orders", secondary_y=False)
    fig.update_yaxes(title_text="Night orders per assigned user", secondary_y=True, rangemode="tozero")
    return style_figure(fig, height=410)
