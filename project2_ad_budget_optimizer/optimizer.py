"""
Budget optimizer.

1. Fits a diminishing-returns response curve for every platform from the daily
   spend and revenue in the data:  revenue = a * spend ^ b   (0 < b < 1).
2. Anchors each curve at the platform's current spend and observed ROAS.
3. Applies the sentiment weight from the Project 1 VADER analysis.
4. Finds the split of the budget, in fixed steps, that maximises the
   sentiment-weighted return, with every platform between the minimum and
   maximum share (exact dynamic-programming search).
"""

import numpy as np
import pandas as pd

import config as C


def fit_elasticities(df):
    daily = df.groupby(["platform", "date"])[["spend", "revenue"]].sum()
    rows = []
    for platform in C.PLATFORMS:
        d = daily.loc[platform]
        x, y = np.log(d["spend"].to_numpy()), np.log(d["revenue"].to_numpy())
        b, a = np.polyfit(x, y, 1)
        fitted = a + b * x
        r2 = 1 - ((y - fitted) ** 2).sum() / ((y - y.mean()) ** 2).sum()
        rows.append({"platform": platform, "elasticity": b, "r_squared": r2, "days": len(d)})
    return pd.DataFrame(rows).set_index("platform")


def response(x, roas, x0, b):
    return roas * x0 * (x / x0) ** b


def allocate(curves, weights):
    steps = C.TOTAL_BUDGET // C.BUDGET_STEP
    lo = int(round(C.MIN_SHARE * steps))
    hi = int(round(C.MAX_SHARE * steps))
    platforms = list(curves.index)
    value = np.zeros(steps + 1)
    value[1:] = -np.inf
    choices = []
    for platform in platforms:
        roas, x0, b = curves.loc[platform, ["roas", "current_spend", "elasticity"]]
        gain = {k: weights[platform] * response(k * C.BUDGET_STEP, roas, x0, b) for k in range(lo, hi + 1)}
        new_value = np.full(steps + 1, -np.inf)
        choice = np.zeros(steps + 1, dtype=int)
        for total in range(steps + 1):
            for k in range(lo, min(hi, total) + 1):
                candidate = value[total - k] + gain[k]
                if candidate > new_value[total]:
                    new_value[total], choice[total] = candidate, k
        value = new_value
        choices.append(choice)
    remaining, plan = steps, {}
    for platform, choice in zip(reversed(platforms), reversed(choices)):
        plan[platform] = choice[remaining] * C.BUDGET_STEP
        remaining -= choice[remaining]
    return pd.Series(plan).reindex(platforms)


def optimise(df, platform_kpis, sentiment_table):
    elasticities = fit_elasticities(df)
    share = platform_kpis.loc[C.PLATFORMS, "spend"] / platform_kpis.loc[C.PLATFORMS, "spend"].sum()
    curves = pd.DataFrame({
        "roas": platform_kpis.loc[C.PLATFORMS, "roas"],
        "current_share": share,
        "current_spend": share * C.TOTAL_BUDGET,
        "elasticity": elasticities["elasticity"],
        "r_squared": elasticities["r_squared"],
    })
    weights = sentiment_table["sentiment_weight"]
    recommended = allocate(curves, weights)

    table = curves.copy()
    table["sentiment_weight"] = weights
    table["recommended_spend"] = recommended
    table["recommended_share"] = recommended / C.TOTAL_BUDGET
    table["change"] = table["recommended_share"] - table["current_share"]
    table["current_revenue"] = response(table["current_spend"], table["roas"], table["current_spend"], table["elasticity"])
    table["projected_revenue"] = response(table["recommended_spend"], table["roas"], table["current_spend"], table["elasticity"])
    table["marginal_roas"] = table["elasticity"] * table["projected_revenue"] / table["recommended_spend"]

    current_total = table["current_revenue"].sum()
    projected_total = table["projected_revenue"].sum()
    summary = {
        "budget": C.TOTAL_BUDGET,
        "current_revenue": current_total,
        "projected_revenue": projected_total,
        "revenue_lift": projected_total / current_total - 1,
        "current_roas": current_total / C.TOTAL_BUDGET,
        "projected_roas": projected_total / C.TOTAL_BUDGET,
    }
    return table, summary
