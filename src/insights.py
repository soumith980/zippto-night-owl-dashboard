"""Generate dashboard insights directly from the selected data."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.styles import format_inr


def build_insights(
    city_margins: pd.DataFrame,
    weekly: pd.DataFrame,
    kpis: dict[str, object],
    experiment: pd.DataFrame,
    experiment_lift_pct: float,
) -> list[str]:
    insights: list[str] = []

    if city_margins.empty:
        insights.append("No Night orders are available for a city contribution comparison under the current filters.")
    else:
        lowest = city_margins.iloc[0]
        insights.append(
            f"{lowest['city']} has the lowest Night contribution margin at "
            f"{format_inr(lowest['night_cm_per_order'])} per Night order "
            f"({int(lowest['night_orders']):,} orders)."
        )

    night_weeks = (
        weekly.loc[weekly["time_band"].eq("Night")]
        .sort_values("week_start")
        .reset_index(drop=True)
    )
    if len(night_weeks) >= 2:
        split = max(1, len(night_weeks) // 2)
        first_average = float(night_weeks.iloc[:split]["delivered_orders"].mean())
        last_average = float(night_weeks.iloc[split:]["delivered_orders"].mean())
        if first_average:
            change = (last_average / first_average - 1) * 100
            direction = "increasing" if change > 0 else "decreasing" if change < 0 else "flat"
            insights.append(
                f"Night orders are {direction}: the latter-half weekly average is "
                f"{abs(change):.1f}% {'above' if change > 0 else 'below' if change < 0 else 'equal to'} "
                f"the first-half average ({last_average:,.0f} vs {first_average:,.0f})."
            )
        else:
            insights.append("Night order trend is not comparable because the first-half average is zero.")
    elif len(night_weeks) == 1:
        insights.append("Only one Night week is in the selected period; a trend direction is not available.")
    else:
        insights.append("No Night orders are available to estimate a weekly trend.")

    night_on_time = float(kpis["night_on_time_pct"])
    day_on_time = float(kpis["day_on_time_pct"])
    if np.isfinite(night_on_time) and np.isfinite(day_on_time):
        difference = night_on_time - day_on_time
        if difference > 0:
            insights.append(
                f"Night on-time delivery is {difference:.2f} percentage points higher than Day "
                f"({night_on_time:.2f}% vs {day_on_time:.2f}%)."
            )
        elif difference < 0:
            insights.append(
                f"Night on-time delivery is {abs(difference):.2f} percentage points lower than Day "
                f"({night_on_time:.2f}% vs {day_on_time:.2f}%)."
            )
        else:
            insights.append(f"Night on-time delivery matches Day at {night_on_time:.2f}%.")
    else:
        insights.append("On-time performance comparison is unavailable for one or both time bands.")

    refunds = kpis["refund_rates"]
    night_refund = float(refunds["Night"])
    day_refund = float(refunds["Day"])
    if np.isfinite(night_refund) and np.isfinite(day_refund):
        difference = night_refund - day_refund
        if difference > 0:
            insights.append(
                f"Night refunds are {difference:.2f} percentage points higher than Day "
                f"({night_refund:.2f}% vs {day_refund:.2f}%)."
            )
        elif difference < 0:
            insights.append(
                f"Night refunds are {abs(difference):.2f} percentage points lower than Day "
                f"({night_refund:.2f}% vs {day_refund:.2f}%)."
            )
        else:
            insights.append(f"Night refunds match Day at {night_refund:.2f}%.")
    else:
        insights.append("Refund comparison is unavailable for one or both time bands.")

    repeat_rate = float(kpis["night_repeat_rate_pct"])
    if np.isfinite(repeat_rate):
        insights.append(
            f"{repeat_rate:.2f}% of Night customers repeated, "
            f"{int(kpis['night_repeat_customers']):,} of {int(kpis['night_customers']):,} customers."
        )
    else:
        insights.append("Night repeat rate is unavailable because there are no Night customers.")

    if np.isfinite(experiment_lift_pct):
        direction = "higher" if experiment_lift_pct > 0 else "lower" if experiment_lift_pct < 0 else "unchanged"
        insights.append(
            f"Free Delivery has {abs(experiment_lift_pct):.2f}% {direction} observed Night orders per assigned user "
            "than Control; this is descriptive and not a significance test."
        )
    else:
        insights.append("Select both experiment groups to compare observed Night orders per assigned user.")

    night_margin = float(kpis["night_contribution_per_order"])
    if np.isfinite(night_margin):
        verdict = "profitable" if night_margin > 0 else "not profitable" if night_margin < 0 else "at break-even"
        insights.append(
            f"Night delivery is {verdict} after modeled fixed store costs "
            f"({format_inr(night_margin)} per Night order; "
            f"{format_inr(float(kpis['night_store_cost']))} store-night cost)."
        )
    else:
        insights.append("Night profitability is unavailable because there are no Night orders in the selected view.")
    return insights
