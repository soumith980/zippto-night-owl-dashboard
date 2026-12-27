"""Business calculations for the Zippto Night Owl dashboard."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Sequence

import numpy as np
import pandas as pd

from src.data_loader import ProjectData

LAUNCH_DATE = date(2026, 9, 28)
MEMO_END_DATE = date(2026, 11, 23)


@dataclass(frozen=True)
class DashboardFilters:
    start_date: date
    end_date: date
    cities: tuple[str, ...] = ()
    store_ids: tuple[str, ...] = ()
    time_bands: tuple[str, ...] = ("Day", "Night")
    experiment_group: str = "All groups"


def filter_orders(orders: pd.DataFrame, filters: DashboardFilters) -> pd.DataFrame:
    mask = (
        orders["status"].eq("DELIVERED")
        & orders["order_date_ist"].between(filters.start_date, filters.end_date)
    )
    if filters.cities:
        mask &= orders["city"].isin(filters.cities)
    if filters.store_ids:
        mask &= orders["store_id"].isin(filters.store_ids)
    if filters.time_bands:
        mask &= orders["time_band"].isin(filters.time_bands)
    if filters.experiment_group != "All groups":
        mask &= orders["experiment_group"].eq(filters.experiment_group)
    return orders.loc[mask].copy()


def store_cost_coverage(
    stores: pd.DataFrame,
    start_date: date,
    end_date: date,
    cost_per_store_night: float,
    *,
    cities: Sequence[str] = (),
    store_ids: Sequence[str] = (),
) -> dict[str, Any]:
    """Calculate enabled store-night cost independent of store order volume."""
    start = max(start_date, LAUNCH_DATE)
    end = end_date
    if end < start:
        calendar_nights = 0
    else:
        calendar_nights = len(pd.date_range(start=start, end=end, freq="D"))

    enabled = stores.loc[stores["night_enabled"]].copy()
    if cities:
        enabled = enabled.loc[enabled["city"].isin(cities)]
    if store_ids:
        enabled = enabled.loc[enabled["store_id"].isin(store_ids)]
    enabled_count = int(enabled["store_id"].nunique())
    total_store_nights = enabled_count * calendar_nights
    return {
        "enabled_stores": enabled_count,
        "calendar_nights": calendar_nights,
        "total_store_nights": total_store_nights,
        "store_cost": float(total_store_nights * cost_per_store_night),
        "stores_by_city": enabled.groupby("city")["store_id"].nunique().to_dict(),
    }


def calculate_kpis(
    orders: pd.DataFrame,
    stores: pd.DataFrame,
    filters: DashboardFilters,
    cost_per_store_night: float,
) -> dict[str, Any]:
    delivered = filter_orders(orders, filters)
    day = delivered.loc[delivered["time_band"].eq("Day")]
    night = delivered.loc[delivered["time_band"].eq("Night")]
    store_cost = store_cost_coverage(
        stores,
        filters.start_date,
        filters.end_date,
        cost_per_store_night,
        cities=filters.cities,
        store_ids=filters.store_ids,
    )

    total_count = int(len(delivered))
    night_count = int(len(night))
    day_count = int(len(day))
    on_time = delivered["delivered_minutes"].le(delivered["promised_minutes"]).fillna(False)
    delivered = delivered.assign(on_time=on_time)
    day = delivered.loc[delivered["time_band"].eq("Day")]
    night = delivered.loc[delivered["time_band"].eq("Night")]

    def rate(numerator: int, denominator: int) -> float:
        return float(numerator / denominator * 100) if denominator else float("nan")

    def contribution_per_order(frame: pd.DataFrame, fixed_cost: float = 0.0) -> float:
        if frame.empty:
            return float("nan")
        return float((frame["contribution_before_store_cost"].sum() - fixed_cost) / len(frame))

    refund_rates: dict[str, float] = {}
    for label, frame in (("Day", day), ("Night", night)):
        gmv = float(frame["gmv"].sum())
        refund_gmv = float(frame["gmv_refund"].clip(upper=0).abs().sum())
        refund_rates[label] = refund_gmv / gmv * 100 if gmv else float("nan")

    night_customer_orders = night.groupby("customer_id")["order_id"].nunique()
    repeat_customers = int(night_customer_orders.ge(2).sum())
    night_customers = int(night_customer_orders.size)

    return {
        "delivered_orders": total_count,
        "night_orders": night_count,
        "day_orders": day_count,
        "night_order_share_pct": rate(night_count, total_count),
        "aov": float(delivered["gmv"].sum() / total_count) if total_count else float("nan"),
        "night_aov": float(night["gmv"].sum() / night_count) if night_count else float("nan"),
        "day_aov": float(day["gmv"].sum() / day_count) if day_count else float("nan"),
        "day_contribution_per_order": contribution_per_order(day),
        "night_contribution_per_order": contribution_per_order(
            night, store_cost["store_cost"]
        ),
        "night_variable_contribution": float(
            night["contribution_before_store_cost"].sum()
        ),
        "night_store_cost": store_cost["store_cost"],
        "night_store_count": store_cost["enabled_stores"],
        "calendar_nights": store_cost["calendar_nights"],
        "total_store_nights": store_cost["total_store_nights"],
        "night_repeat_rate_pct": rate(repeat_customers, night_customers),
        "night_repeat_customers": repeat_customers,
        "night_customers": night_customers,
        "night_on_time_pct": rate(int(night["on_time"].sum()), night_count),
        "day_on_time_pct": rate(int(day["on_time"].sum()), day_count),
        "refund_rates": refund_rates,
        "refund_gmv_by_band": {
            "Day": float(day["gmv_refund"].clip(upper=0).abs().sum()),
            "Night": float(night["gmv_refund"].clip(upper=0).abs().sum()),
        },
        "gmv_by_band": {
            "Day": float(day["gmv"].sum()),
            "Night": float(night["gmv"].sum()),
        },
        "on_time_by_band": {
            "Day": int(day["on_time"].sum()),
            "Night": int(night["on_time"].sum()),
        },
        "variable_contribution_by_band": {
            "Day": float(day["contribution_before_store_cost"].sum()),
            "Night": float(night["contribution_before_store_cost"].sum()),
        },
        "store_cost_coverage": store_cost,
        "orders": delivered,
    }


def city_night_margins(
    orders: pd.DataFrame,
    stores: pd.DataFrame,
    filters: DashboardFilters,
    cost_per_store_night: float,
) -> pd.DataFrame:
    night = filter_orders(orders, filters).query("time_band == 'Night'")
    columns = ["city", "night_orders", "night_contribution", "night_store_cost", "night_cm_per_order"]
    if night.empty:
        return pd.DataFrame(columns=columns)

    coverage = store_cost_coverage(
        stores,
        filters.start_date,
        filters.end_date,
        cost_per_store_night,
        cities=filters.cities,
        store_ids=filters.store_ids,
    )
    stores_by_city = coverage["stores_by_city"]
    result = (
        night.groupby("city", as_index=False)
        .agg(
            night_orders=("order_id", "nunique"),
            night_contribution=("contribution_before_store_cost", "sum"),
        )
    )
    result["night_store_cost"] = (
        result["city"].map(stores_by_city).fillna(0)
        * coverage["calendar_nights"]
        * cost_per_store_night
    )
    result["night_cm_per_order"] = (
        result["night_contribution"] - result["night_store_cost"]
    ) / result["night_orders"]
    return result.sort_values("night_cm_per_order", ascending=True).reset_index(drop=True)


def city_repeat_rates(orders: pd.DataFrame, filters: DashboardFilters) -> pd.DataFrame:
    night = filter_orders(orders, filters).query("time_band == 'Night'")
    columns = ["city", "night_customers", "repeat_customers", "repeat_rate_pct"]
    if night.empty:
        return pd.DataFrame(columns=columns)
    by_customer = (
        night.groupby(["city", "customer_id"])["order_id"].nunique().rename("orders")
    )
    result = (
        by_customer.ge(2)
        .groupby(level="city")
        .agg(repeat_customers="sum", night_customers="size")
        .reset_index()
    )
    result["repeat_rate_pct"] = result["repeat_customers"] / result["night_customers"] * 100
    return result.sort_values("city").reset_index(drop=True)


def weekly_order_trend(orders: pd.DataFrame, filters: DashboardFilters) -> pd.DataFrame:
    if filters.end_date < filters.start_date:
        return pd.DataFrame(columns=["week_start", "time_band", "delivered_orders"])
    delivered = filter_orders(orders, filters)
    counts = (
        delivered.groupby(["week_start", "time_band"])["order_id"]
        .nunique()
        .rename("delivered_orders")
    )
    start_week = pd.Timestamp(filters.start_date) - pd.Timedelta(
        days=filters.start_date.weekday()
    )
    end_week = pd.Timestamp(filters.end_date) - pd.Timedelta(
        days=filters.end_date.weekday()
    )
    weeks = pd.date_range(start=start_week, end=end_week, freq="W-MON")
    complete_index = pd.MultiIndex.from_product(
        [weeks, ["Day", "Night"]], names=["week_start", "time_band"]
    )
    result = (
        counts.reindex(complete_index, fill_value=0)
        .reset_index()
    )
    return result.sort_values(["week_start", "time_band"]).reset_index(drop=True)


def hourly_order_distribution(orders: pd.DataFrame, filters: DashboardFilters) -> pd.DataFrame:
    delivered = filter_orders(orders, filters)
    counts = delivered.groupby("hour")["order_id"].nunique().reindex(range(24), fill_value=0)
    return pd.DataFrame(
        {
            "hour": range(24),
            "delivered_orders": counts.to_numpy(),
            "time_band": ["Night" if hour < 4 else "Day" for hour in range(24)],
        }
    )


def experiment_metrics(
    assignments: pd.DataFrame,
    customers: pd.DataFrame,
    filtered_orders: pd.DataFrame,
    filters: DashboardFilters,
) -> pd.DataFrame:
    """Count assigned users before joining orders so zero-order users remain."""
    eligible = assignments.loc[
        assignments["assigned_at"].dt.date.le(filters.end_date)
        & assignments["assigned_at"].dt.date.ge(LAUNCH_DATE)
    ].merge(
        customers[["customer_id", "city"]],
        on="customer_id",
        how="left",
        validate="one_to_one",
    )
    if filters.cities:
        eligible = eligible.loc[eligible["city"].isin(filters.cities)]
    if filters.experiment_group != "All groups":
        eligible = eligible.loc[
            eligible["experiment_group"].eq(filters.experiment_group)
        ]

    denominator = (
        eligible.groupby("experiment_group")["customer_id"]
        .nunique()
        .rename("assigned_users")
    )
    night_orders = filtered_orders.loc[filtered_orders["time_band"].eq("Night")]
    order_counts = (
        night_orders.groupby("experiment_group")["order_id"]
        .nunique()
        .rename("night_orders")
    )
    result = pd.concat([denominator, order_counts], axis=1).fillna(0).reset_index()
    result["assigned_users"] = result["assigned_users"].astype(int)
    result["night_orders"] = result["night_orders"].astype(int)
    result["orders_per_assigned_user"] = np.divide(
        result["night_orders"],
        result["assigned_users"],
        out=np.zeros(len(result), dtype=float),
        where=result["assigned_users"].to_numpy() != 0,
    )
    return result.sort_values("experiment_group").reset_index(drop=True)


def experiment_lift(metrics: pd.DataFrame) -> float:
    groups = metrics.set_index("experiment_group")
    if not {"Free Delivery", "Control"}.issubset(groups.index):
        return float("nan")
    control_rate = float(groups.loc["Control", "orders_per_assigned_user"])
    free_rate = float(groups.loc["Free Delivery", "orders_per_assigned_user"])
    if control_rate == 0:
        return float("nan")
    return (free_rate / control_rate - 1) * 100


def validation_metrics(project: ProjectData) -> dict[str, Any]:
    """Calculate unfiltered launch-window values used for the CFO target cross-check."""
    max_date = max(project.orders["order_date_ist"])
    end_date = min(max_date, MEMO_END_DATE)
    filters = DashboardFilters(
        start_date=LAUNCH_DATE,
        end_date=end_date,
        cities=(),
        store_ids=(),
        time_bands=("Day", "Night"),
        experiment_group="All groups",
    )
    kpis = calculate_kpis(
        project.orders,
        project.stores,
        filters,
        float(project.cost_sheet["night_store_cost_per_store_per_night_inr"]),
    )
    city_margin = city_night_margins(
        project.orders,
        project.stores,
        filters,
        float(project.cost_sheet["night_store_cost_per_store_per_night_inr"]),
    )
    experiment = experiment_metrics(
        project.assignments, project.customers, kpis["orders"], filters
    )
    baseline_orders = kpis.pop("orders")
    kpis["net_gmv"] = float(
        baseline_orders["gmv"].sum() + baseline_orders["gmv_refund"].sum()
    )
    kpis["all_week_delivered_orders"] = project.quality["all_week_delivered_orders"]
    kpis["city_night_margins"] = city_margin
    kpis["experiment"] = experiment
    kpis["experiment_lift_pct"] = experiment_lift(experiment)
    return kpis
