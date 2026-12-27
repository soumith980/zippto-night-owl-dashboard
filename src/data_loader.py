"""Read-only loading, cleaning, and data-quality checks for project datasets."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

INDIA_TZ = "Asia/Kolkata"
CITY_NAMES = {
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "blr": "Bengaluru",
    "bombay": "Mumbai",
    "mumbai": "Mumbai",
    "gurgaon": "Gurugram",
    "gurugram": "Gurugram",
    "hyd": "Hyderabad",
    "hyderabad": "Hyderabad",
}


@dataclass(frozen=True)
class ProjectData:
    orders: pd.DataFrame
    stores: pd.DataFrame
    customers: pd.DataFrame
    assignments: pd.DataFrame
    rider_costs: pd.DataFrame
    cost_sheet: dict[str, Any]
    quality: dict[str, Any]
    orders_source: str


def standardize_city(values: pd.Series) -> pd.Series:
    cleaned = values.astype("string").str.strip()
    normalized = cleaned.str.casefold()
    mapped = normalized.map(CITY_NAMES)
    return mapped.fillna(cleaned.str.title()).astype("string")


def parse_ist_timestamps(values: pd.Series) -> pd.Series:
    """Convert explicit offsets to IST; interpret naive timestamps as local IST."""
    text = values.astype("string").str.strip()
    aware_mask = text.str.contains(r"(?:Z|[+-]\d{2}:?\d{2})$", case=False, regex=True, na=False)
    parsed = pd.Series(
        pd.NaT,
        index=values.index,
        dtype=pd.DatetimeTZDtype(unit="ns", tz=INDIA_TZ),
    )

    if aware_mask.any():
        aware = pd.to_datetime(
            text.loc[aware_mask], format="mixed", utc=True, errors="coerce"
        ).dt.tz_convert(INDIA_TZ)
        parsed.loc[aware_mask] = aware
    if (~aware_mask).any():
        naive = pd.to_datetime(
            text.loc[~aware_mask], format="mixed", errors="coerce"
        ).dt.tz_localize(INDIA_TZ)
        parsed.loc[~aware_mask] = naive
    return parsed


def _as_bool(values: pd.Series) -> pd.Series:
    if pd.api.types.is_bool_dtype(values):
        return values.fillna(False)
    normalized = values.astype("string").str.strip().str.casefold()
    return normalized.isin({"true", "1", "yes", "y"})


def _read_raw_orders(path: Path) -> pd.DataFrame:
    return pd.read_csv(
        path,
        dtype={
            "order_id": "string",
            "customer_id": "string",
            "store_id": "string",
            "rider_id": "string",
            "city": "string",
        },
    )


def _deduplicate_raw_orders(
    raw_orders: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, int]]:
    raw = raw_orders.copy()
    raw["is_test"] = _as_bool(raw["is_test"])
    non_test = raw.loc[~raw["is_test"]].copy()
    exact_duplicates = int(non_test.duplicated().sum())
    exact_deduplicated = non_test.drop_duplicates()
    duplicate_id_copies = int(exact_deduplicated["order_id"].duplicated().sum())
    cleaned = exact_deduplicated.drop_duplicates(subset=["order_id"], keep="first").copy()
    return cleaned, {
        "raw_rows": int(len(raw)),
        "test_rows": int(raw["is_test"].sum()),
        "exact_duplicate_copies": exact_duplicates,
        "duplicate_order_id_copies": duplicate_id_copies,
        "cleaned_rows_expected": int(len(cleaned)),
        "raw_utc_timestamp_rows": int(
            raw["created_at"].astype("string").str.endswith("Z", na=False).sum()
        ),
    }


def _linked_refunds(cleaned_raw: pd.DataFrame) -> pd.Series:
    refunds = cleaned_raw.loc[
        cleaned_raw["status"].astype("string").str.upper().eq("REFUNDED"),
        ["order_id", "gmv"],
    ].copy()
    if refunds.empty:
        return pd.Series(dtype="float64", name="gmv_refund")

    refunds["order_id"] = refunds["order_id"].astype("string").str.replace(
        r"-R$", "", regex=True
    )
    refunds["gmv"] = pd.to_numeric(refunds["gmv"], errors="coerce")
    if refunds["gmv"].isna().any() or refunds["gmv"].gt(0).any():
        raise ValueError("Refund rows must have numeric, non-positive GMV values.")
    return refunds.groupby("order_id", dropna=False)["gmv"].sum().rename("gmv_refund")


def _calculate_order_contribution(
    orders: pd.DataFrame,
    rider_costs: pd.DataFrame,
    cost_sheet: dict[str, Any],
) -> pd.DataFrame:
    result = orders.copy()
    result["created_at"] = parse_ist_timestamps(result["created_at"])
    if result["created_at"].isna().any():
        count = int(result["created_at"].isna().sum())
        raise ValueError(f"{count:,} cleaned orders have unparseable created_at timestamps.")
    result["city"] = standardize_city(result["city"])
    result["order_date_ist"] = result["created_at"].dt.date
    result["hour"] = result["created_at"].dt.hour.astype("int8")
    result["time_band"] = np.where(result["hour"].between(0, 3), "Night", "Day")
    result["week_start"] = (
        result["created_at"].dt.tz_localize(None).dt.normalize()
        - pd.to_timedelta(result["created_at"].dt.day_of_week, unit="D")
    )
    result["status"] = result["status"].astype("string").str.strip().str.upper()
    for column in ("gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"):
        result[column] = pd.to_numeric(result[column], errors="coerce")

    if "gmv_refund" not in result:
        result["gmv_refund"] = 0.0
    result["gmv_refund"] = pd.to_numeric(result["gmv_refund"], errors="coerce").fillna(0.0)
    result["after_refund_gmv"] = result["gmv"] + result["gmv_refund"]

    cost_by_hour = rider_costs.set_index("hour")["rider_cost_per_order"]
    result["rider_cost_per_order"] = result["hour"].map(cost_by_hour)
    if result["rider_cost_per_order"].isna().any():
        missing_hours = sorted(
            int(hour)
            for hour in result.loc[
                result["rider_cost_per_order"].isna(), "hour"
            ].unique()
        )
        raise ValueError(f"Rider costs are missing for order hours: {missing_hours}.")

    margin = float(cost_sheet["gross_margin_on_goods"])
    packaging = float(cost_sheet["packaging_cost_per_order"])
    result["packaging_cost"] = packaging
    result["net_revenue"] = (
        (result["after_refund_gmv"] - result["discount"]) * margin
        + result["delivery_fee"]
    ).round(2)
    result["contribution_before_store_cost"] = (
        result["net_revenue"] - result["rider_cost_per_order"] - packaging
    ).round(2)
    return result


def load_project_data(project_root: Path) -> ProjectData:
    """Load required local project data without changing source files."""
    root = Path(project_root)
    raw_dir = root / "data" / "raw"
    required_paths = {
        "orders": raw_dir / "orders.csv",
        "stores": raw_dir / "stores.csv",
        "customers": raw_dir / "customers.csv",
        "experiment assignments": raw_dir / "experiment_assignment.csv",
        "rider hourly costs": raw_dir / "cost_rider_by_hour.csv",
        "cost assumptions": raw_dir / "cost_sheet.json",
    }
    missing = [str(path) for path in required_paths.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            "Required dashboard data file(s) are missing:\n- " + "\n- ".join(missing)
        )

    raw_orders = _read_raw_orders(required_paths["orders"])
    raw_cleaned, raw_quality = _deduplicate_raw_orders(raw_orders)

    stores = pd.read_csv(
        required_paths["stores"],
        dtype={"store_id": "string", "city": "string"},
    )
    stores["city"] = standardize_city(stores["city"])
    stores["night_enabled"] = _as_bool(stores["night_enabled"])

    customers = pd.read_csv(
        required_paths["customers"],
        dtype={"customer_id": "string", "city": "string"},
        parse_dates=["signup_date"],
    )
    customers["city"] = standardize_city(customers["city"])

    assignments = pd.read_csv(
        required_paths["experiment assignments"],
        dtype={"customer_id": "string", "experiment_group": "string"},
        parse_dates=["assigned_at"],
    )
    group_names = {
        "free_delivery": "Free Delivery",
        "control": "Control",
    }
    assignments["experiment_group"] = (
        assignments["experiment_group"].astype("string").str.strip().str.casefold().map(group_names)
    )
    if assignments["experiment_group"].isna().any():
        raise ValueError("Experiment assignments contain unrecognized experiment_group values.")

    rider_costs = pd.read_csv(required_paths["rider hourly costs"])
    rider_costs["hour"] = pd.to_numeric(rider_costs["hour"], errors="raise").astype(int)
    rider_costs["rider_cost_per_order"] = pd.to_numeric(
        rider_costs["rider_cost_per_order"], errors="raise"
    )
    if rider_costs["hour"].duplicated().any() or set(rider_costs["hour"]) != set(range(24)):
        raise ValueError("Rider hourly costs must contain exactly one row for each hour 0–23.")

    cost_sheet = json.loads(required_paths["cost assumptions"].read_text(encoding="utf-8"))
    for key in (
        "gross_margin_on_goods",
        "packaging_cost_per_order",
        "night_store_cost_per_store_per_night_inr",
    ):
        if key not in cost_sheet:
            raise ValueError(f"Cost assumptions file is missing required key: {key}")

    merged_path = root / "data" / "cleaned" / "merged_orders.csv"
    fix_path = root / "data" / "cleaned" / "fix_orders.csv"
    if merged_path.is_file():
        orders = pd.read_csv(
            merged_path,
            dtype={
                "order_id": "string",
                "customer_id": "string",
                "store_id": "string",
                "city": "string",
            },
        )
        source_path = merged_path
        source_name = "data/cleaned/merged_orders.csv"
    elif fix_path.is_file():
        orders = pd.read_csv(
            fix_path,
            dtype={
                "order_id": "string",
                "customer_id": "string",
                "store_id": "string",
                "city": "string",
            },
        )
        source_path = fix_path
        source_name = "data/cleaned/fix_orders.csv"
    else:
        orders = raw_cleaned.copy()
        source_path = required_paths["orders"]
        source_name = "data/raw/orders.csv (cleaned in memory)"

    orders = orders.drop(
        columns=[column for column in orders.columns if column.lower().startswith("unnamed:")],
        errors="ignore",
    )
    if "is_test" in orders and _as_bool(orders["is_test"]).any():
        raise ValueError(f"Selected cleaned source {source_path} contains test orders.")
    if orders["order_id"].isna().any():
        raise ValueError(f"Selected cleaned source {source_path} contains missing order IDs.")
    if orders["order_id"].duplicated().any():
        raise ValueError(f"Selected cleaned source {source_path} contains duplicate order IDs.")

    if "gmv_refund" in orders.columns:
        supplied_refunds = pd.to_numeric(orders["gmv_refund"], errors="coerce").fillna(0.0)
        refunds_by_order = _linked_refunds(raw_cleaned)
        linked_refunds = orders["order_id"].map(refunds_by_order).fillna(0.0)
        refunds_match = bool(np.allclose(supplied_refunds, linked_refunds, atol=0.01))
        orders["gmv_refund"] = linked_refunds
    else:
        orders["gmv_refund"] = orders["order_id"].map(_linked_refunds(raw_cleaned)).fillna(0.0)
        refunds_match = True

    orders = _calculate_order_contribution(orders, rider_costs, cost_sheet)
    orders = orders.merge(
        assignments[["customer_id", "experiment_group"]],
        on="customer_id",
        how="left",
        validate="many_to_one",
    )
    delivered = orders["status"].eq("DELIVERED")
    quality = {
        **raw_quality,
        "cleaned_rows_loaded": int(len(orders)),
        "cleaned_rows_match_raw": len(orders) == raw_quality["cleaned_rows_expected"],
        "cleaned_duplicate_order_ids": int(orders["order_id"].duplicated().sum()),
        "cleaned_test_rows": int(
            _as_bool(orders["is_test"]).sum() if "is_test" in orders else 0
        ),
        "cleaned_city_values": sorted(orders["city"].dropna().unique().tolist()),
        "missing_cleaned_city_rows": int(orders["city"].isna().sum()),
        "missing_delivered_minutes_on_delivered_orders": int(
            orders.loc[delivered, "delivered_minutes"].isna().sum()
        ),
        "refund_values_match_linked_raw_rows": refunds_match,
        "assignment_join_coverage_pct": float(
            orders["experiment_group"].notna().mean() * 100
        ),
        "refund_row_count": int(
            raw_cleaned["status"].astype("string").str.upper().eq("REFUNDED").sum()
        ),
        "unmatched_refund_order_count": int(
            len(
                set(_linked_refunds(raw_cleaned).index)
                - set(orders.loc[delivered, "order_id"])
            )
        ),
        "all_week_delivered_orders": int(delivered.sum()),
        "enabled_store_count": int(stores["night_enabled"].sum()),
        "store_count": int(len(stores)),
        "assignment_rows": int(len(assignments)),
        "assignment_unique_users": int(assignments["customer_id"].nunique()),
        "rider_cost_hour_count": int(rider_costs["hour"].nunique()),
        "max_order_date_ist": str(max(orders["order_date_ist"])),
        "orders_source": source_name,
    }
    return ProjectData(
        orders=orders,
        stores=stores,
        customers=customers,
        assignments=assignments,
        rider_costs=rider_costs,
        cost_sheet=cost_sheet,
        quality=quality,
        orders_source=source_name,
    )
