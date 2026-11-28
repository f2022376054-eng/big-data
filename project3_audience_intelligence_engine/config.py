"""
Shared settings for the Pakistan Social Audience & Campaign Intelligence Engine.
"""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
RESULTS_DIR = os.path.join(BASE_DIR, "results")
SITE_DATA_DIR = os.path.join(BASE_DIR, "web", "data")

POSTS_CSV = os.path.join(DATA_DIR, "posts.csv")
COMMENTS_CSV = os.path.join(DATA_DIR, "comments.csv")
LABELS_CSV = os.path.join(DATA_DIR, "comment_labels.csv")
CATALOGUE_CSV = os.path.join(DATA_DIR, "product_catalogue.csv")

RANDOM_STATE = 42
N_POSTS = 3000
N_COMMENTERS = 4000
COLLECTION_DATE = "2026-11-20"

PRODUCT_CATEGORY = "Lawn suit"
BRANDS = {
    "Brand A": 1.00,
    "Brand B": 0.80,
    "Brand C": 0.65,
    "Brand D": 0.45,
    "Brand E": 0.30,
}
PLATFORMS = {
    "Instagram": {"weight": 0.45, "reach": 1.00, "has_views": "video", "has_shares": False},
    "TikTok":    {"weight": 0.30, "reach": 1.60, "has_views": "all", "has_shares": True},
    "Facebook":  {"weight": 0.25, "reach": 0.70, "has_views": "video", "has_shares": True},
}
CONTENT_TYPES = {
    "Reel":              {"weight": 0.22, "reach": 1.45, "comment_rate": 1.00, "video": True},
    "Product photo":     {"weight": 0.24, "reach": 0.70, "comment_rate": 1.10, "video": False},
    "Influencer post":   {"weight": 0.14, "reach": 1.30, "comment_rate": 0.85, "video": True},
    "Styling video":     {"weight": 0.14, "reach": 1.15, "comment_rate": 1.05, "video": True},
    "Sale announcement": {"weight": 0.16, "reach": 0.95, "comment_rate": 1.60, "video": False},
    "Eid campaign":      {"weight": 0.10, "reach": 1.35, "comment_rate": 1.25, "video": True},
}
CONTENT_PLURAL = {
    "Reel": "reels", "Product photo": "product photos", "Influencer post": "influencer posts",
    "Styling video": "styling videos", "Sale announcement": "sale announcements", "Eid campaign": "Eid campaign posts",
}
CAMPAIGNS = {
    "Summer Lawn":      0.28,
    "Eid Collection":   0.20,
    "Azadi Collection": 0.12,
    "11.11 Sale":       0.15,
    "12.12 Sale":       0.15,
    "Festive Pret":     0.10,
}
CITIES = ["Karachi", "Lahore", "Islamabad", "Rawalpindi", "Faisalabad", "Multan", "Peshawar", "Quetta", "Sialkot", "Hyderabad"]
SIZES = ["XS", "small", "medium", "large", "XL"]

TOPICS = ["price", "discount", "delivery", "availability", "sizing", "fabric", "purchase", "praise", "complaint"]
TOPIC_LABELS = {
    "price": "Price inquiry",
    "discount": "Discount request",
    "delivery": "Delivery question",
    "availability": "Availability",
    "sizing": "Sizing & fit",
    "fabric": "Fabric quality",
    "purchase": "Purchase interest",
    "praise": "Praise",
    "complaint": "Order complaint",
}
SEGMENT_NAMES = {
    "price": "Price checkers",
    "discount": "Discount-focused shoppers",
    "delivery": "Delivery-concerned shoppers",
    "availability": "Availability seekers",
    "sizing": "Size & fit askers",
    "fabric": "Quality-conscious buyers",
    "purchase": "Ready-to-buy customers",
    "praise": "Brand admirers",
    "complaint": "Dissatisfied customers",
}

DISCOVERY_K_RANGE = range(20, 46, 5)
SEGMENT_K_RANGE = range(4, 11)
CONTENT_CLUSTERS = 4
MIN_COMMENTS_PER_USER = 3
ANOMALY_Z = 3.0
COMPLAINT_P_VALUE = 0.001
ANOMALY_CONTAMINATION = 0.02

POSITIVE_THRESHOLD = 0.05
NEGATIVE_THRESHOLD = -0.05
