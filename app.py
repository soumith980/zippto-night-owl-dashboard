"""Streamlit entry point for ZIPTO NIGHT OWL."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.calculations import (
    LAUNCH_DATE,
    MEMO_END_DATE,
    DashboardFilters,
    calculate_kpis,
    city_night_margins,
    city_repeat_rates,
    experiment_lift,
    experiment_metrics,
    hourly_order_distribution,
    weekly_order_trend,
)
from src.charts import (
    city_contribution_bar,
    city_repeat_bar,
    contribution_bar,
    day_night_donut,
    experiment_grouped_bars,
    hourly_order_bar,
    on_time_bar,
    refund_rate_bar,
    weekly_order_line,
)
from src.data_loader import ProjectData, load_project_data
from src.insights import build_insights
from src.styles import format_inr

st.set_page_config(
    page_title="ZIPTO NIGHT OWL | Night Delivery Analytics",
    layout="wide",
)


@st.cache_data(show_spinner="Validating local project datasets...")
def get_project_data(project_root: str) -> ProjectData:
    return load_project_data(Path(project_root))


def show_chart(figure: go.Figure, alt: str) -> None:
    st.plotly_chart(
        figure,
        width="stretch",
        config={"displayModeBar": False, "scrollZoom": False},
        alt=alt,
    )


def show_kpi_row(kpis: dict[str, object]) -> None:
    metrics = [
        (
            "Total delivered orders",
            f"{int(kpis['delivered_orders']):,}",
            "Delivered, deduplicated, non-test orders in the selected filters.",
        ),
        (
            "Night orders",
            f"{int(kpis['night_orders']):,}",
            "Delivered orders created from 00:00 through 03:59 IST.",
        ),
        (
            "Night order share",
            f"{float(kpis['night_order_share_pct']):.2f}%"
            if np.isfinite(float(kpis["night_order_share_pct"]))
            else "—",
            "Night delivered orders divided by all selected delivered orders.",
        ),
        (
            "Average order value",
            format_inr(float(kpis["aov"])),
            "Sum of delivered-order GMV divided by delivered orders; refunds are shown separately.",
        ),
        (
            "Day contribution / order",
            format_inr(float(kpis["day_contribution_per_order"])),
            "Day variable contribution divided by Day delivered orders; no Night store cost is applied.",
        ),
        (
            "Night contribution / order",
            format_inr(float(kpis["night_contribution_per_order"])),
            "Night variable contribution less selected enabled-store × calendar-night costs, divided by Night delivered orders. Zero-order store-nights are included.",
        ),
        (
            "Night repeat rate",
            f"{float(kpis['night_repeat_rate_pct']):.2f}%"
            if np.isfinite(float(kpis["night_repeat_rate_pct"]))
            else "—",
            "Customers with at least two Night delivered orders divided by customers with one or more.",
        ),
        (
            "Night on-time delivery",
            f"{float(kpis['night_on_time_pct']):.2f}%"
            if np.isfinite(float(kpis["night_on_time_pct"]))
            else "—",
            "Night delivered orders within promised minutes divided by all Night delivered orders.",
        ),
    ]
    for start in range(0, len(metrics), 2):
        columns = st.columns(2)
        for column, (label, value, help_text) in zip(columns, metrics[start : start + 2]):
            column.metric(label, value, help=help_text, border=True)


project_root = Path(__file__).resolve().parent
st.title("ZIPTO NIGHT OWL", anchor=False)
st.subheader("Night Delivery Performance & Unit Economics Dashboard")
st.caption("CFO Overview | Launch Date: 28 September 2026")

try:
    project_data = get_project_data(str(project_root))
except (FileNotFoundError, ValueError, KeyError) as error:
    st.error(str(error), icon=":material/error:")
    st.stop()

available_dates = project_data.orders["order_date_ist"]
min_data_date = min(available_dates)
max_data_date = max(available_dates)
default_start = max(LAUNCH_DATE, min_data_date)
default_end = min(MEMO_END_DATE, max_data_date)
if max_data_date < LAUNCH_DATE:
    default_start = min_data_date
city_options = sorted(project_data.orders["city"].dropna().unique().tolist())
store_options = sorted(project_data.stores["store_id"].dropna().unique().tolist())

with st.sidebar:
    st.header("Dashboard filters")
    date_selection = st.date_input(
        "Date range (IST)",
        value=(default_start, default_end),
        min_value=min_data_date,
        max_value=max_data_date,
        help="Both endpoints are included. Dates before launch are available for context; store-night cost starts at launch.",
        key="date_range",
    )
    if isinstance(date_selection, tuple) and len(date_selection) == 2:
        start_date, end_date = date_selection
    elif isinstance(date_selection, date):
        start_date = end_date = date_selection
    else:
        start_date, end_date = default_start, default_end

    selected_cities = st.multiselect(
        "City",
        options=city_options,
        default=[],
        help="Leave empty to include all cities.",
        key="cities",
    )
    selected_bands = st.multiselect(
        "Day / Night",
        options=["Day", "Night"],
        default=["Day", "Night"],
        help="Night is 00:00–03:59 IST; Day is all other hours.",
        key="time_bands",
    )
    selected_stores = st.multiselect(
        "Store",
        options=store_options,
        default=[],
        help="Leave empty to include all stores. Store costs include enabled stores even on zero-order nights.",
        key="store_ids",
    )
    experiment_group = st.selectbox(
        "Experiment group",
        options=["All groups", "Free Delivery", "Control"],
        index=0,
        help="Filters order-based views and the experiment chart. Select All groups to compare both arms.",
        key="experiment_group",
    )
    st.divider()
    st.caption(
        f"Data: {min_data_date:%d %b %Y} – {max_data_date:%d %b %Y} IST"
    )
    st.caption(f"Order calculations use {project_data.orders_source}.")
    st.caption(
        "Contribution uses the full enabled-store cost pool for the selected city/store/date footprint; "
        "experiment filtering does not split fixed costs between arms."
    )

filters = DashboardFilters(
    start_date=start_date,
    end_date=end_date,
    cities=tuple(selected_cities),
    store_ids=tuple(selected_stores),
    time_bands=tuple(selected_bands),
    experiment_group=experiment_group,
)
store_cost_rate = float(
    project_data.cost_sheet["night_store_cost_per_store_per_night_inr"]
)
kpis = calculate_kpis(
    project_data.orders, project_data.stores, filters, store_cost_rate
)
filtered_orders = kpis["orders"]
city_margins = city_night_margins(
    project_data.orders, project_data.stores, filters, store_cost_rate
)
city_repeats = city_repeat_rates(project_data.orders, filters)
weekly = weekly_order_trend(project_data.orders, filters)
hourly = hourly_order_distribution(project_data.orders, filters)
experiment = experiment_metrics(
    project_data.assignments,
    project_data.customers,
    filtered_orders,
    filters,
)
lift = experiment_lift(experiment)

st.caption(
    f"Showing {start_date:%d %b %Y} – {end_date:%d %b %Y} IST · "
    f"{int(kpis['delivered_orders']):,} delivered orders · "
    f"{int(kpis['night_store_count']):,} enabled stores × "
    f"{int(kpis['calendar_nights']):,} calendar nights = "
    f"{format_inr(float(kpis['night_store_cost']), 0)} modeled Night store cost."
)
show_kpi_row(kpis)

st.header("Performance and unit economics")
left, right = st.columns(2)
with left.container(border=True):
    st.subheader("Day vs Night orders")
    show_chart(
        day_night_donut(filtered_orders),
        "Delivered order mix split between Day and Night.",
    )
with right.container(border=True):
    st.subheader("Contribution margin per order")
    show_chart(
        contribution_bar(
            float(kpis["day_contribution_per_order"]),
            float(kpis["night_contribution_per_order"]),
        ),
        "Day and Night contribution margin per delivered order, with a zero reference.",
    )

left, right = st.columns(2)
with left.container(border=True):
    st.subheader("City-wise Night contribution")
    show_chart(
        city_contribution_bar(city_margins),
        "Night contribution margin per order by city, ordered from lowest to highest with order counts on hover.",
    )
with right.container(border=True):
    st.subheader("Weekly Day vs Night orders")
    show_chart(
        weekly_order_line(weekly),
        "Weekly delivered Day and Night order counts across the selected period.",
    )

left, right = st.columns(2)
with left.container(border=True):
    st.subheader("Hourly order distribution")
    show_chart(
        hourly_order_bar(hourly),
        "Delivered orders by hour in IST, highlighting Night hours from midnight to 03:59.",
    )
with right.container(border=True):
    st.subheader("On-time delivery comparison")
    show_chart(
        on_time_bar(kpis["on_time_by_band"], {"Day": kpis["day_orders"], "Night": kpis["night_orders"]}),
        "Share of delivered Day and Night orders delivered within their promised minutes.",
    )

left, right = st.columns(2)
with left.container(border=True):
    st.subheader("Refund rate comparison")
    show_chart(
        refund_rate_bar(kpis["refund_rates"]),
        "Refunded GMV as a percentage of GMV for Day and Night orders.",
    )
with right.container(border=True):
    st.subheader("Night repeat rate by city")
    show_chart(
        city_repeat_bar(city_repeats),
        "Share of Night customers with at least two Night orders, by city.",
    )

st.header("Free Delivery experiment")
st.caption(
    "Descriptive comparison only; no statistical significance test is performed. "
    "Assigned-user denominators retain users with zero Night orders. A Store filter limits the order numerator, "
    "not the assignment population."
)
with st.container(border=True):
    if experiment.empty:
        st.info("No assigned users match the selected date, city, and experiment-group filters.")
    else:
        show_chart(
            experiment_grouped_bars(experiment),
            "Assigned users, Night order counts, and Night orders per assigned user by experiment group.",
        )
        if np.isfinite(lift):
            st.metric(
                "Observed Free Delivery lift",
                f"{lift:+.2f}%",
                help="Relative difference in Night orders per assigned user versus Control; descriptive, not a significance result.",
            )
        else:
            st.info("Select both experiment groups to calculate the observed percentage lift.")
        st.dataframe(
            experiment.rename(
                columns={
                    "experiment_group": "Experiment group",
                    "assigned_users": "Assigned users",
                    "night_orders": "Night orders",
                    "orders_per_assigned_user": "Night orders / assigned user",
                }
            ),
            hide_index=True,
            alt="Experiment assignment denominators and Night order rates by group.",
        )

st.header("Business insights")
insights = build_insights(city_margins, weekly, kpis, experiment, lift)
for insight in insights:
    st.markdown(f"- {insight}")

with st.expander("Data validation checks"):
    quality = project_data.quality
    quality_rows = [
        {"Validation": "Raw rows excluded as tests", "Result": f"{quality['test_rows']:,}"},
        {
            "Validation": "Exact duplicate copies removed",
            "Result": f"{quality['exact_duplicate_copies']:,}",
        },
        {
            "Validation": "Duplicate order-ID copies removed",
            "Result": f"{quality['duplicate_order_id_copies']:,}",
        },
        {
            "Validation": "Cleaned rows reconcile to raw inputs",
            "Result": "Pass" if quality["cleaned_rows_match_raw"] else "Investigate",
        },
        {
            "Validation": "Duplicate IDs in selected cleaned data",
            "Result": f"{quality['cleaned_duplicate_order_ids']:,}",
        },
        {
            "Validation": "Refund field matches linked raw rows",
            "Result": "Pass" if quality["refund_values_match_linked_raw_rows"] else "Investigate",
        },
    ]
    st.dataframe(
        pd.DataFrame(quality_rows),
        hide_index=True,
        alt="Data quality checks calculated from the locally supplied input files.",
    )
