"""
Marketing KPI definitions.
"""

import numpy as np
import pandas as pd

import config as C

KPI_COLUMNS = ["ctr", "cpc", "conversion_rate", "cpa", "roas"]


def add_kpis(df):
    df = df.copy()
    df["ctr"] = df["clicks"] / df["impressions"]
    df["cpc"] = df["spend"] / df["clicks"]
    df["conversion_rate"] = df["conversions"] / df["clicks"]
    df["cpa"] = df["spend"] / df["conversions"].replace(0, np.nan)
    df["roas"] = df["revenue"] / df["spend"]
    return df


def summarise(agg, by):
    totals = agg.groupby(by)[["records"] + C.METRICS].sum()
    return add_kpis(totals)


def with_overall(table):
    overall = table[["records"] + C.METRICS].sum().to_frame("Overall").T
    return pd.concat([table, add_kpis(overall)])


def rounded_kpis(agg):
    table = summarise(agg, ["platform"])
    return table[KPI_COLUMNS].round(6).sort_index()
