"""Shared dashboard colors and Plotly formatting."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

COLORS = {
    "background": "#101D32",
    "card": "#1D304B",
    "teal": "#22C6B0",
    "day": "#4C9BE8",
    "night": "#A78BFA",
    "positive": "#28C99A",
    "negative": "#F06B70",
    "warning": "#F3B64B",
    "text": "#F3F6FA",
    "secondary_text": "#A8B8CC",
    "grid": "rgba(168, 184, 204, 0.16)",
}


def style_figure(fig: go.Figure, *, height: int = 360) -> go.Figure:
    """Apply the shared dark palette to a Plotly figure."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor=COLORS["card"],
        plot_bgcolor=COLORS["card"],
        font={"color": COLORS["text"], "family": "Arial, sans-serif", "size": 12},
        title={"font": {"size": 16, "color": COLORS["text"]}, "x": 0.02, "xanchor": "left"},
        margin={"l": 24, "r": 24, "t": 48, "b": 36},
        height=height,
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "right",
            "x": 1,
            "font": {"color": COLORS["secondary_text"]},
        },
        hoverlabel={
            "bgcolor": COLORS["background"],
            "font": {"color": COLORS["text"]},
        },
    )
    fig.update_xaxes(
        gridcolor=COLORS["grid"],
        zerolinecolor=COLORS["grid"],
        linecolor=COLORS["grid"],
        tickfont={"color": COLORS["secondary_text"]},
    )
    fig.update_yaxes(
        gridcolor=COLORS["grid"],
        zerolinecolor=COLORS["grid"],
        linecolor=COLORS["grid"],
        tickfont={"color": COLORS["secondary_text"]},
    )
    return fig


def format_inr(value: Any, decimals: int = 2) -> str:
    """Format a numeric value as Indian rupees."""
    if value is None:
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if number != number:
        return "—"
    if number < 0:
        return f"-₹{abs(number):,.{decimals}f}"
    return f"₹{number:,.{decimals}f}"
