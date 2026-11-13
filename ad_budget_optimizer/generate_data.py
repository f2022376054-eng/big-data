"""
Generates the simulated NovaTech advertising datasets (10k, 100k, 1m and 10m records)
and the simulated ad-comment dataset for Instagram, Facebook and TikTok.

Usage:
    python generate_data.py              all sizes
    python generate_data.py 10k 100k     selected sizes
"""

import os
import sys
import time

import numpy as np
import pandas as pd
from scipy import stats

import config as C

CHUNK_SIZE = 1_000_000

PRODUCTS = ["MouthPad", "drone", "robot hand", "smart guitar", "camera rig", "solar hat", "AI glasses"]

POSITIVE_COMMENTS = [
    "Love this {product}!",
    "Just ordered the {product}, can't wait 🔥",
    "This is actually so cool",
    "Need this {product} in my life 😍",
    "Best gadget ad I've seen all week",
    "Take my money already",
    "Got mine last week and it's amazing",
    "The {product} looks incredible",
    "Wow this is genius",
    "My brother has the {product} and he loves it",
    "Finally something new and exciting",
    "Great quality, fast delivery to {city}",
    "Perfect gift idea, thanks NovaTech",
    "This is so fun to watch",
    "Bought two, worth every rupee",
    "Honestly impressive tech",
    "Can't stop watching this ad haha",
    "Super happy with my order",
]

NEUTRAL_COMMENTS = [
    "How much is the {product} in Pakistan?",
    "Is delivery available in {city}?",
    "Price?",
    "Does it come in black?",
    "When does the {product} launch?",
    "Available in {city}?",
    "Is cash on delivery an option?",
    "Which colours are there?",
    "What is the battery capacity?",
    "Can I order this from {city}",
    "DM me the details",
    "Is there a warranty on the {product}?",
    "What size is it",
    "Link?",
    "Same price in stores?",
]

NEGATIVE_COMMENTS = [
    "Looks like a scam",
    "Way too expensive for what it is",
    "Ordered a month ago and still waiting, terrible service",
    "Stop showing me this ad",
    "Another useless gadget",
    "Battery life looks bad",
    "Mine broke after two days",
    "Fake reviews everywhere",
    "Nobody needs a {product}",
    "Overpriced and disappointing",
    "Worst customer support ever",
    "This {product} is a waste of money",
    "The {product} looks cheap and fragile",
]

COMMENT_MIX = {
    "Instagram": (146, 34, 20),
    "Facebook":  (99, 64, 37),
    "TikTok":    (107, 45, 48),
}


def mean_one(rng, sigma, size):
    return rng.lognormal(-sigma ** 2 / 2, sigma, size)


def normalised_multipliers(table):
    probs = np.array([v[0] for v in table.values()])
    mults = np.array([v[1] for v in table.values()])
    return probs / probs.sum(), mults / (probs * mults).sum()


def daily_factors():
    rng = np.random.default_rng(C.RANDOM_STATE)
    budget = mean_one(rng, C.DAILY_BUDGET_SIGMA, (len(C.PLATFORMS), C.DAYS))
    budget /= budget.mean(axis=1, keepdims=True)
    elasticity = np.array([C.PLATFORM_PARAMS[p]["elasticity"] for p in C.PLATFORMS])
    efficiency = budget ** (elasticity[:, None] - 1)
    efficiency /= ((budget * efficiency).sum(axis=1) / budget.sum(axis=1))[:, None]
    return budget, efficiency


def platform_arrays():
    keys = ["share", "ctr", "cpc", "cvr", "aov"]
    arrays = {k: np.array([C.PLATFORM_PARAMS[p][k] for p in C.PLATFORMS]) for k in keys}
    arrays["share"] = arrays["share"] / arrays["share"].sum()
    return arrays


def campaign_arrays():
    weights = np.array([v["weight"] for v in C.CAMPAIGNS.values()])
    weights = weights / weights.sum()
    strength = np.array([v["strength"] for v in C.CAMPAIGNS.values()])
    return weights, strength / (weights * strength).sum()


def poisson(u, lam):
    lam = np.asarray(lam, dtype=float)
    out = np.zeros(lam.shape)
    positive = lam > 0
    out[positive] = stats.poisson.ppf(u[positive], lam[positive])
    return out.astype(np.int64)


def make_chunk(streams, m, budget, efficiency, plat, camp_w, camp_m, dates):
    cat, spend_rng, click_rng, imp_rng, conv_rng, rev_rng, fault_rng = streams
    age_p, age_m = normalised_multipliers(C.AGE_GROUPS)
    dev_p, dev_m = normalised_multipliers(C.DEVICES)
    city_names = np.array(list(C.CITIES))
    city_p = np.array(list(C.CITIES.values()))
    gender_names = np.array(list(C.GENDERS))
    gender_p = np.array(list(C.GENDERS.values()))

    day = cat.integers(0, C.DAYS, m)
    p = cat.choice(len(C.PLATFORMS), m, p=plat["share"])
    c = cat.choice(len(C.CAMPAIGNS), m, p=camp_w)
    age = cat.choice(len(C.AGE_GROUPS), m, p=age_p)
    device = cat.choice(len(C.DEVICES), m, p=dev_p)
    gender = cat.choice(len(gender_names), m, p=gender_p / gender_p.sum())
    city = cat.choice(len(city_names), m, p=city_p / city_p.sum())

    spend = C.MEAN_SPEND_PER_RECORD * budget[p, day] * mean_one(spend_rng, 0.5, m)
    expected_clicks = spend / plat["cpc"][p] * mean_one(click_rng, 0.15, m)
    clicks = poisson(click_rng.random(m), expected_clicks)
    impressions = poisson(imp_rng.random(m), expected_clicks / plat["ctr"][p] * mean_one(imp_rng, 0.1, m))
    impressions = np.maximum(impressions, clicks)
    expected_conv = clicks * plat["cvr"][p] * camp_m[c] * age_m[age] * dev_m[device] * efficiency[p, day]
    conversions = np.minimum(poisson(conv_rng.random(m), expected_conv), clicks)
    revenue = conversions * plat["aov"][p] * mean_one(rev_rng, 0.25, m)

    df = pd.DataFrame({
        "date": dates[day],
        "campaign": np.array(list(C.CAMPAIGNS))[c],
        "platform": np.array(C.PLATFORMS)[p],
        "impressions": impressions,
        "clicks": clicks,
        "spend": spend.round(2),
        "conversions": conversions,
        "revenue": revenue.round(2),
        "age_group": np.array(list(C.AGE_GROUPS))[age],
        "gender": gender_names[gender],
        "city": city_names[city],
        "device": np.array(list(C.DEVICES))[device],
    })
    return inject_faults(fault_rng, df)


def inject_faults(rng, df):
    n_bad = int(round(len(df) * C.FAULTY_SHARE))
    if n_bad == 0:
        return df
    idx = rng.choice(len(df), n_bad, replace=False)
    groups = np.array_split(idx, 5)
    df.loc[groups[0], "clicks"] = df.loc[groups[0], "impressions"] + rng.integers(1, 50, len(groups[0]))
    df.loc[groups[1], "spend"] = -df.loc[groups[1], "spend"]
    df.loc[groups[2], "conversions"] = df.loc[groups[2], "clicks"] + rng.integers(1, 5, len(groups[2]))
    df.loc[groups[3], "platform"] = ""
    df.loc[groups[4], "city"] = ""
    return df


def generate_dataset(name, n):
    path = C.dataset_path(name)
    budget, efficiency = daily_factors()
    plat = platform_arrays()
    camp_w, camp_m = campaign_arrays()
    dates = pd.date_range(C.START_DATE, periods=C.DAYS).strftime("%Y-%m-%d").to_numpy()
    streams = [np.random.default_rng(seq) for seq in np.random.SeedSequence([C.RANDOM_STATE, n]).spawn(7)]
    start = time.perf_counter()
    written = 0
    while written < n:
        m = min(CHUNK_SIZE, n - written)
        chunk = make_chunk(streams, m, budget, efficiency, plat, camp_w, camp_m, dates)
        chunk.to_csv(path, mode="w" if written == 0 else "a", header=written == 0, index=False)
        written += m
    size_mb = os.path.getsize(path) / 1024 ** 2
    print(f"  {name:>4}: {n:>10,} records  {size_mb:8.1f} MB  {time.perf_counter() - start:6.1f} s")


def generate_ad_comments():
    cities = list(C.CITIES)
    rows = []
    for i, (platform, mix) in enumerate(COMMENT_MIX.items()):
        rng = np.random.default_rng([C.RANDOM_STATE, i])
        texts = []
        for bank, count in zip((POSITIVE_COMMENTS, NEUTRAL_COMMENTS, NEGATIVE_COMMENTS), mix):
            for template in rng.choice(bank, count):
                texts.append(template.format(product=rng.choice(PRODUCTS), city=rng.choice(cities)))
        for j in rng.permutation(len(texts)):
            rows.append({"platform": platform, "comment_id": f"{platform[:2].upper()}{len(rows) + 1:04d}", "text": texts[j]})
    pd.DataFrame(rows).to_csv(C.AD_COMMENTS, index=False, encoding="utf-8-sig")
    print(f"  ad comments: {len(rows)} written to {os.path.basename(C.AD_COMMENTS)}")


def main():
    os.makedirs(C.DATA_DIR, exist_ok=True)
    names = sys.argv[1:] or list(C.DATASET_SIZES)
    print("Generating advertising datasets")
    for name in names:
        generate_dataset(name, C.DATASET_SIZES[name])
    generate_ad_comments()


if __name__ == "__main__":
    main()
