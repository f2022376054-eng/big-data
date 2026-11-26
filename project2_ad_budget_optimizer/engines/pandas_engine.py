"""
Pandas engine: loads the whole dataset into the memory of one machine.
"""

import pandas as pd

import config as C


def quality_checks(df):
    return {
        "missing values": df.isna().any(axis=1),
        "unknown platform": df["platform"].notna() & ~df["platform"].isin(C.PLATFORMS),
        "spend not positive": ~(df["spend"] > 0),
        "negative revenue": df["revenue"] < 0,
        "conversions exceed clicks": df["conversions"] > df["clicks"],
        "clicks exceed impressions": df["clicks"] > df["impressions"],
    }


def clean(df):
    invalid = pd.concat(quality_checks(df), axis=1).any(axis=1)
    return df[~invalid]


def load_clean(path):
    df = pd.read_csv(path)
    return clean(df), len(df)


def run(path):
    df, total = load_clean(path)
    agg = df.groupby(["platform", "campaign"])[C.METRICS].sum()
    agg.insert(0, "records", df.groupby(["platform", "campaign"]).size())
    return agg.reset_index(), total
