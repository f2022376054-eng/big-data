"""
Digital Advertising Budget Optimizer
------------------------------------
How should NovaTech split its next Rs. 1 million of advertising across
Facebook, Instagram, Google, TikTok and YouTube?

    1. Data quality       - faulty records are detected and removed
    2. KPIs               - CTR, CPC, conversion rate, CPA, ROAS and revenue
    3. Breakdowns         - by platform, campaign, audience and month
    4. Sentiment          - Project 1 VADER analysis as a brand-health signal
    5. Budget optimizer   - diminishing-returns curves + constrained allocation

Outputs:
    results/*.csv         - every table used in the report
    charts/*.png          - figures used in the report

Usage:
    python main.py            analyse the default dataset (1m)
    python main.py 10m        analyse another generated dataset
"""

import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config as C
import optimizer
import sentiment
from engines import pandas_engine
from kpis import KPI_COLUMNS, add_kpis, with_overall

COLOR_MAIN = "#2a78d6"
COLOR_ALT = "#f0a73a"
COLOR_POS = "#2a78d6"
COLOR_NEU = "#8a8984"
COLOR_NEG = "#e34948"
COLOR_INK = "#0b0b0b"
COLOR_MUTED = "#52514e"
COLOR_GRID = "#e4e3df"
PLATFORM_COLORS = {
    "Google": "#2a78d6", "Instagram": "#c2418f", "Facebook": "#4c5fd5",
    "YouTube": "#e34948", "TikTok": "#1f9e89",
}


def aggregate(df, by):
    grouped = df.groupby(by)
    table = grouped[C.METRICS].sum()
    table.insert(0, "records", grouped.size())
    return add_kpis(table)


def quality_table(raw, clean):
    checks = pandas_engine.quality_checks(raw)
    rows = [{"check": name, "records": int(mask.sum())} for name, mask in checks.items()]
    rows.append({"check": "records loaded", "records": len(raw)})
    rows.append({"check": "records removed", "records": len(raw) - len(clean)})
    rows.append({"check": "records kept", "records": len(clean)})
    return pd.DataFrame(rows)


def save_csv(df, name, index=True):
    df.to_csv(os.path.join(C.RESULTS_DIR, name), index=index, encoding="utf-8-sig")


def style_axes(ax, title, xlabel="", ylabel=""):
    ax.set_title(title, fontsize=12, fontweight="bold", color=COLOR_INK, loc="left", pad=12)
    ax.set_xlabel(xlabel, fontsize=9, color=COLOR_MUTED)
    ax.set_ylabel(ylabel, fontsize=9, color=COLOR_MUTED)
    ax.tick_params(colors=COLOR_MUTED, labelsize=9, length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(COLOR_GRID)
    ax.set_axisbelow(True)


def save_chart(fig, name):
    fig.savefig(os.path.join(C.CHART_DIR, name), dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def hbar(labels, values, title, xlabel, name, colors=COLOR_MAIN, fmt="{:.2f}"):
    fig, ax = plt.subplots(figsize=(7, max(2.5, 0.42 * len(labels) + 1)))
    bars = ax.barh(labels[::-1], values[::-1], color=colors[::-1] if isinstance(colors, list) else colors, height=0.62)
    ax.xaxis.grid(True, color=COLOR_GRID, linewidth=0.8)
    for bar, value in zip(bars, values[::-1]):
        ax.text(bar.get_width(), bar.get_y() + bar.get_height() / 2, " " + fmt.format(value),
                va="center", fontsize=8, color=COLOR_MUTED)
    style_axes(ax, title, xlabel)
    save_chart(fig, name)


def make_charts(platforms, campaigns, monthly, audience, sentiment_table, budget):
    os.makedirs(C.CHART_DIR, exist_ok=True)
    plt.rcParams["font.family"] = "DejaVu Sans"
    order = platforms.sort_values("roas", ascending=False)
    colors = [PLATFORM_COLORS[p] for p in order.index]

    hbar(list(order.index), list(order["roas"]), "ROAS by platform", "Revenue per Rs. 1 of spend",
         "01_platform_roas.png", colors)

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    for ax, column, title, fmt in (
        (axes[0], "cpc", "Cost per click (Rs.)", "{:.1f}"),
        (axes[1], "cpa", "Cost per acquisition (Rs.)", "{:,.0f}"),
    ):
        data = platforms.loc[order.index, column]
        bars = ax.bar(data.index, data.values, color=colors, width=0.6)
        ax.yaxis.grid(True, color=COLOR_GRID, linewidth=0.8)
        for bar, value in zip(bars, data.values):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), fmt.format(value),
                    ha="center", va="bottom", fontsize=8, color=COLOR_MUTED)
        style_axes(ax, title)
    fig.suptitle("Cheap clicks do not mean cheap customers", x=0.07, ha="left", fontsize=12,
                 fontweight="bold", color=COLOR_INK, y=1.04)
    save_chart(fig, "02_cpc_vs_cpa.png")

    camp = campaigns.sort_values("roas", ascending=False)
    hbar(list(camp.index), list(camp["roas"]), "ROAS by campaign", "Revenue per Rs. 1 of spend",
         "03_campaign_roas.png")

    fig, ax = plt.subplots(figsize=(8, 3.8))
    for platform in C.PLATFORMS:
        series = monthly.loc[platform, "roas"]
        ax.plot(series.index, series.values, marker="o", markersize=3, linewidth=1.8,
                color=PLATFORM_COLORS[platform], label=platform)
    ax.yaxis.grid(True, color=COLOR_GRID, linewidth=0.8)
    ax.legend(frameon=False, fontsize=8, ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.15))
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    style_axes(ax, "Monthly ROAS by platform", ylabel="ROAS")
    save_chart(fig, "04_monthly_roas.png")

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4))
    for ax, dim in zip(axes, ("age_group", "device")):
        data = audience[audience["dimension"] == dim].set_index("segment")["roas"]
        bars = ax.bar(data.index, data.values, color=COLOR_MAIN, width=0.6)
        ax.yaxis.grid(True, color=COLOR_GRID, linewidth=0.8)
        for bar, value in zip(bars, data.values):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), f"{value:.2f}",
                    ha="center", va="bottom", fontsize=8, color=COLOR_MUTED)
        style_axes(ax, f"ROAS by {dim.replace('_', ' ')}")
    save_chart(fig, "05_audience_roas.png")

    scored = sentiment_table.dropna(subset=["avg_sentiment"]).sort_values("avg_sentiment", ascending=False)
    fig, ax = plt.subplots(figsize=(7, 3.2))
    left = np.zeros(len(scored))
    for column, color, name in (("Positive_share", COLOR_POS, "Positive"),
                                ("Neutral_share", COLOR_NEU, "Neutral"),
                                ("Negative_share", COLOR_NEG, "Negative")):
        values = scored[column].to_numpy() * 100
        ax.barh(scored.index[::-1], values[::-1], left=left[::-1], color=color, height=0.6, label=name)
        left += values
    for i, (platform, row) in enumerate(scored.iloc[::-1].iterrows()):
        ax.text(101, i, f"avg {row['avg_sentiment']:+.3f}", va="center", fontsize=8, color=COLOR_MUTED)
    ax.set_xlim(0, 118)
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(0.45, -0.18))
    style_axes(ax, "Comment sentiment by platform (VADER)", "% of comments")
    save_chart(fig, "06_platform_sentiment.png")

    fig, ax = plt.subplots(figsize=(8, 4.2))
    x = np.linspace(C.MIN_SHARE * C.TOTAL_BUDGET, C.MAX_SHARE * C.TOTAL_BUDGET, 200)
    for platform, row in budget.iterrows():
        y = optimizer.response(x, row["roas"], row["current_spend"], row["elasticity"])
        ax.plot(x / 1000, y / 1000, color=PLATFORM_COLORS[platform], linewidth=1.8,
                label=f"{platform} (b = {row['elasticity']:.2f})")
        ax.scatter([row["current_spend"] / 1000], [row["current_revenue"] / 1000],
                   color=PLATFORM_COLORS[platform], marker="o", s=22, zorder=3)
        ax.scatter([row["recommended_spend"] / 1000], [row["projected_revenue"] / 1000],
                   color=PLATFORM_COLORS[platform], marker="D", s=26, edgecolor="white", zorder=3)
    ax.grid(True, color=COLOR_GRID, linewidth=0.8)
    ax.legend(frameon=False, fontsize=8)
    style_axes(ax, "Diminishing returns: revenue response curves (o current, ◆ recommended)",
               "Spend (Rs. thousand)", "Revenue (Rs. thousand)")
    save_chart(fig, "07_response_curves.png")

    fig, ax = plt.subplots(figsize=(8, 3.8))
    idx = np.arange(len(budget))
    ax.bar(idx - 0.2, budget["current_share"] * 100, width=0.4, color=COLOR_NEU, label="Current split")
    ax.bar(idx + 0.2, budget["recommended_share"] * 100, width=0.4, color=COLOR_MAIN, label="Recommended split")
    for i, (cur, rec) in enumerate(zip(budget["current_share"], budget["recommended_share"])):
        ax.text(i - 0.2, cur * 100, f"{cur:.0%}", ha="center", va="bottom", fontsize=8, color=COLOR_MUTED)
        ax.text(i + 0.2, rec * 100, f"{rec:.0%}", ha="center", va="bottom", fontsize=8, color=COLOR_INK)
    ax.set_xticks(idx, budget.index)
    ax.yaxis.grid(True, color=COLOR_GRID, linewidth=0.8)
    ax.legend(frameon=False, fontsize=8)
    style_axes(ax, "Rs. 1 million budget: current vs recommended split", ylabel="% of budget")
    save_chart(fig, "08_budget_split.png")


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else C.ANALYSIS_DATASET
    path = C.dataset_path(name)
    if not os.path.exists(path):
        sys.exit(f"{path} not found. Run: python generate_data.py {name}")
    os.makedirs(C.RESULTS_DIR, exist_ok=True)

    print(f"Loading {os.path.basename(path)}")
    raw = pd.read_csv(path)
    df = pandas_engine.clean(raw)
    quality = quality_table(raw, df)
    save_csv(quality, "data_quality.csv", index=False)
    print(f"  {len(raw):,} records loaded, {len(raw) - len(df):,} faulty records removed")
    del raw

    print("Calculating KPIs")
    platforms = aggregate(df, "platform").reindex(C.PLATFORMS)
    campaigns = aggregate(df, "campaign").sort_values("roas", ascending=False)
    platform_campaign = aggregate(df, ["platform", "campaign"])
    df["month"] = df["date"].str[:7]
    monthly = aggregate(df, ["platform", "month"])
    audience = pd.concat(
        [aggregate(df, dim).reset_index().rename(columns={dim: "segment"}).assign(dimension=dim)
         for dim in ("age_group", "gender", "city", "device")],
        ignore_index=True,
    )[["dimension", "segment", "records"] + C.METRICS + KPI_COLUMNS]

    save_csv(with_overall(platforms.sort_values("roas", ascending=False)), "platform_kpis.csv")
    save_csv(with_overall(campaigns), "campaign_kpis.csv")
    save_csv(platform_campaign, "platform_campaign_kpis.csv")
    save_csv(monthly, "monthly_kpis.csv")
    save_csv(audience, "audience_kpis.csv", index=False)

    print("Scoring comments with the Project 1 sentiment model")
    comments = sentiment.score_comments()
    sentiment_table = sentiment.platform_sentiment(comments)
    save_csv(comments, "comment_scores.csv", index=False)
    save_csv(sentiment_table, "platform_sentiment.csv")

    print("Optimising the budget")
    budget, summary = optimizer.optimise(df, platforms, sentiment_table)
    save_csv(budget, "budget_recommendation.csv")
    save_csv(pd.Series(summary, name="value").to_frame(), "budget_summary.csv")

    make_charts(platforms, campaigns, monthly, audience, sentiment_table, budget)

    show = with_overall(platforms.sort_values("roas", ascending=False))
    print("\nPlatform performance")
    print(f"  {'Platform':<10}{'CTR':>8}{'CPC':>8}{'Conv.':>8}{'CPA':>8}{'ROAS':>7}")
    for platform, r in show.iterrows():
        print(f"  {platform:<10}{r['ctr']:>8.2%}{r['cpc']:>8.1f}{r['conversion_rate']:>8.1%}"
              f"{r['cpa']:>8,.0f}{r['roas']:>7.2f}")

    print("\nCampaign ROAS")
    for campaign, r in campaigns.iterrows():
        print(f"  {campaign:<24}{r['roas']:>6.2f}")

    print("\nSentiment by platform")
    for platform, r in sentiment_table.iterrows():
        score = "no comments" if pd.isna(r["avg_sentiment"]) else f"{r['avg_sentiment']:+.3f}"
        print(f"  {platform:<10}{score:>12}   {r['effect_on_budget']}")

    print("\nBudget recommendation (Rs. 1,000,000)")
    print(f"  {'Platform':<10}{'Current':>9}{'Recommended':>13}{'Amount':>11}{'b':>7}")
    for platform, r in budget.iterrows():
        print(f"  {platform:<10}{r['current_share']:>9.0%}{r['recommended_share']:>13.0%}"
              f"{r['recommended_spend']:>11,.0f}{r['elasticity']:>7.3f}")
    print(f"\n  Current split revenue:   Rs. {summary['current_revenue']:,.0f}")
    print(f"  Projected revenue:       Rs. {summary['projected_revenue']:,.0f}")
    print(f"  Revenue lift:            {summary['revenue_lift']:+.2%}")
    print(f"\nResults written to {C.RESULTS_DIR}")
    print(f"Charts written to {C.CHART_DIR}")


if __name__ == "__main__":
    main()
