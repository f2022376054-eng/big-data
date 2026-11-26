"""
Shared settings for the Digital Advertising Budget Optimizer.
"""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
RESULTS_DIR = os.path.join(BASE_DIR, "results")
CHART_DIR = os.path.join(BASE_DIR, "charts")
WORK_DIR = os.path.join(BASE_DIR, "work")

RANDOM_STATE = 42

DATASET_SIZES = {
    "10k": 10_000,
    "100k": 100_000,
    "1m": 1_000_000,
    "10m": 10_000_000,
}
ANALYSIS_DATASET = "1m"

START_DATE = "2025-11-01"
DAYS = 365

PLATFORMS = ["Google", "Instagram", "Facebook", "YouTube", "TikTok"]

PLATFORM_PARAMS = {
    "Google":    {"share": 0.272, "ctr": 0.033983, "cpc": 27.9385, "cvr": 0.040951, "aov": 2903.20, "elasticity": 0.3342},
    "Instagram": {"share": 0.210, "ctr": 0.013493, "cpc": 23.0303, "cvr": 0.029066, "aov": 2747.23, "elasticity": 0.3844},
    "Facebook":  {"share": 0.226, "ctr": 0.011000, "cpc": 23.6381, "cvr": 0.025936, "aov": 2501.02, "elasticity": 0.4011},
    "YouTube":   {"share": 0.174, "ctr": 0.008008, "cpc": 30.0296, "cvr": 0.022038, "aov": 3302.33, "elasticity": 0.4474},
    "TikTok":    {"share": 0.118, "ctr": 0.009503, "cpc": 18.9093, "cvr": 0.014012, "aov": 2300.70, "elasticity": 0.6886},
}

CAMPAIGNS = {
    "MouthPad Launch":        {"weight": 0.1289, "strength": 2.3784},
    "Drone Promo":            {"weight": 0.1289, "strength": 3.1721},
    "Robot Hand Demo":        {"weight": 0.1289, "strength": 2.1256},
    "Smart Guitar Pre-order": {"weight": 0.1289, "strength": 2.6389},
    "Camera Rig Awareness":   {"weight": 0.1289, "strength": 3.3134},
    "Solar Hat Summer Sale":  {"weight": 0.1289, "strength": 3.8694},
    "AI Glasses Teaser":      {"weight": 0.1289, "strength": 2.7219},
    "Brand Retargeting":      {"weight": 0.0975, "strength": 5.4332},
}

CITIES = {
    "Karachi": 0.24, "Lahore": 0.21, "Islamabad": 0.12, "Rawalpindi": 0.09,
    "Faisalabad": 0.10, "Multan": 0.08, "Peshawar": 0.09, "Quetta": 0.07,
}
AGE_GROUPS = {
    "18-24": (0.30, 0.85), "25-34": (0.33, 1.15), "35-44": (0.19, 1.10),
    "45-54": (0.11, 0.90), "55+": (0.07, 0.75),
}
GENDERS = {"Male": 0.56, "Female": 0.44}
DEVICES = {"Mobile": (0.78, 1.00), "Desktop": (0.16, 1.25), "Tablet": (0.06, 0.90)}

MEAN_SPEND_PER_RECORD = 1200.0
DAILY_BUDGET_SIGMA = 0.35
FAULTY_SHARE = 0.004

COLUMNS = [
    "date", "campaign", "platform", "impressions", "clicks", "spend",
    "conversions", "revenue", "age_group", "gender", "city", "device",
]
METRICS = ["impressions", "clicks", "spend", "conversions", "revenue"]

TOTAL_BUDGET = 1_000_000
BUDGET_STEP = 10_000
MIN_SHARE = 0.05
MAX_SHARE = 0.40
SENTIMENT_WEIGHT = 0.5

COMMENTS_PER_PLATFORM = 200
PROJECT1_COMMENTS = os.path.join(DATA_DIR, "youtube_comments_project1.csv")
AD_COMMENTS = os.path.join(DATA_DIR, "ad_comments.csv")

POSITIVE_THRESHOLD = 0.05
NEGATIVE_THRESHOLD = -0.05


def dataset_path(name):
    return os.path.join(DATA_DIR, f"ad_data_{name}.csv")
