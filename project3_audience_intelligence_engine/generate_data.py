"""
Builds the simulated class-demonstration dataset:

    data/posts.csv              Table A - social media posts (women's lawn suits)
    data/comments.csv           Table B - collected comments (raw text only)
    data/product_catalogue.csv  product context with PKR prices
    data/comment_labels.csv     the generator's own topic for each comment, kept
                                apart and used only to evaluate the clustering

Every record is simulated. Brands are anonymised (Brand A to Brand E) and no
figure represents a real brand's measurements.

Usage:
    python generate_data.py
"""

import os

import numpy as np
import pandas as pd

import config as C

TEMPLATES = {
    "price": [
        ("Price please?", "English"),
        ("Price?", "English"),
        ("What's the price of this suit?", "English"),
        ("How much is this one?", "English"),
        ("Price bohat zyada hai.", "Roman Urdu"),
        ("Is suit ki price kya hai?", "Roman Urdu"),
        ("Price kitni hai?", "Roman Urdu"),
        ("Unstitched ki price batayein", "Roman Urdu"),
        ("Itna mehnga kyun hai?", "Roman Urdu"),
        ("قیمت کیا ہے؟", "Urdu"),
        ("اس سوٹ کی قیمت بتائیں", "Urdu"),
    ],
    "discount": [
        ("Any discount on this suit?", "English"),
        ("Is there a sale coming?", "English"),
        ("Any promo code?", "English"),
        ("Sale kab lagegi?", "Roman Urdu"),
        ("11.11 pe discount milega?", "Roman Urdu"),
        ("Koi discount code hai?", "Roman Urdu"),
        ("Sale mein ye bhi shamil hai?", "Roman Urdu"),
        ("12.12 ko kitna off hoga?", "Roman Urdu"),
        ("کیا اس پر ڈسکاؤنٹ ہے؟", "Urdu"),
        ("سیل کب لگے گی؟", "Urdu"),
    ],
    "delivery": [
        ("How many days for delivery to {city}?", "English"),
        ("Do you deliver to {city}?", "English"),
        ("What are the delivery charges?", "English"),
        ("Delivery kitne din mein hogi?", "Roman Urdu"),
        ("{city} mein delivery kab tak hogi?", "Roman Urdu"),
        ("Cash on delivery available hai?", "Roman Urdu"),
        ("Delivery charges kitne hain?", "Roman Urdu"),
        ("ڈیلیوری کتنے دن میں ہوگی؟", "Urdu"),
        ("کیا {city} میں ڈیلیوری ہوتی ہے؟", "Urdu"),
    ],
    "availability": [
        ("Is this available in {city}?", "English"),
        ("Is this still in stock?", "English"),
        ("When will this be restocked?", "English"),
        ("Ye {city} outlet pe available hai?", "Roman Urdu"),
        ("Restock kab hoga?", "Roman Urdu"),
        ("Stock khatam ho gaya kya?", "Roman Urdu"),
        ("Online available hai ya sirf store mein?", "Roman Urdu"),
        ("کیا یہ {city} میں دستیاب ہے؟", "Urdu"),
        ("یہ دوبارہ کب آئے گا؟", "Urdu"),
    ],
    "sizing": [
        ("Do you have this in {size}?", "English"),
        ("Please share the size chart", "English"),
        ("Is the stitched version true to size?", "English"),
        ("{size} size available hai?", "Roman Urdu"),
        ("Size chart share kar dein", "Roman Urdu"),
        ("Stitched mein milega?", "Roman Urdu"),
        ("Shirt ki length kitni hai?", "Roman Urdu"),
        ("کیا {size} سائز موجود ہے؟", "Urdu"),
        ("سائز چارٹ بھیج دیں", "Urdu"),
    ],
    "fabric": [
        ("Is the fabric pure lawn?", "English"),
        ("Does the colour fade after washing?", "English"),
        ("Is the dupatta chiffon or lawn?", "English"),
        ("Fabric quality kaisi hai?", "Roman Urdu"),
        ("Kapra patla to nahi?", "Roman Urdu"),
        ("Dupatta kis fabric ka hai?", "Roman Urdu"),
        ("Wash ke baad rang to nahi jata?", "Roman Urdu"),
        ("کپڑا کیسا ہے؟", "Urdu"),
        ("کیا کپڑا اصلی لان ہے؟", "Urdu"),
    ],
    "purchase": [
        ("Inbox me details send kar dein.", "Roman Urdu"),
        ("Mujhe ye chahiye", "Roman Urdu"),
        ("Order kaise karein?", "Roman Urdu"),
        ("Booking kar dein please", "Roman Urdu"),
        ("I want to order this", "English"),
        ("DM sent, please reply", "English"),
        ("How can I place an order?", "English"),
        ("Need this in two colours, sending a message now", "English"),
        ("مجھے یہ آرڈر کرنا ہے", "Urdu"),
        ("آرڈر کیسے کریں؟", "Urdu"),
    ],
    "praise": [
        ("Very beautiful dress!", "English"),
        ("Gorgeous colours 😍", "English"),
        ("Love this print", "English"),
        ("Absolutely stunning collection", "English"),
        ("Bohat pyara suit hai", "Roman Urdu"),
        ("Zabardast collection ❤️", "Roman Urdu"),
        ("Kya khoobsurat print hai", "Roman Urdu"),
        ("Bohat acha lag raha hai", "Roman Urdu"),
        ("ماشاءاللہ بہت خوبصورت", "Urdu"),
        ("بہت پیارا سوٹ ہے", "Urdu"),
    ],
    "complaint": [
        ("Ordered last week, still waiting.", "English"),
        ("Wrong size received and no reply from support", "English"),
        ("Quality was nothing like the picture, very disappointed", "English"),
        ("Ordered {days} days ago, still not delivered", "English"),
        ("Customer service response nahi kar rahi", "Roman Urdu"),
        ("Order abhi tak nahi aaya, bohat bura experience", "Roman Urdu"),
        ("Paise wapis karein, kapra bakwas nikla", "Roman Urdu"),
        ("Rang pehli wash mein utar gaya, ghatiya quality", "Roman Urdu"),
        ("آرڈر ابھی تک نہیں آیا", "Urdu"),
        ("بہت برا تجربہ، کوئی جواب نہیں دیتا", "Urdu"),
    ],
}

LANGUAGE_WEIGHTS = {"English": 0.40, "Roman Urdu": 0.48, "Urdu": 0.12}

BASE_TOPIC_MIX = {
    "price": 0.17, "discount": 0.08, "delivery": 0.10, "availability": 0.10, "sizing": 0.09,
    "fabric": 0.07, "purchase": 0.12, "praise": 0.22, "complaint": 0.05,
}
CONTENT_TOPIC_SHIFT = {
    "Reel": {"praise": 1.3, "purchase": 1.1},
    "Product photo": {"price": 1.5, "availability": 1.2, "fabric": 1.2},
    "Influencer post": {"praise": 1.6, "price": 0.8},
    "Styling video": {"sizing": 1.8, "fabric": 1.4},
    "Sale announcement": {"discount": 3.0, "price": 1.3, "praise": 0.5},
    "Eid campaign": {"availability": 1.5, "delivery": 1.4, "purchase": 1.4},
}
CAMPAIGN_TOPIC_SHIFT = {
    "11.11 Sale": {"discount": 2.0, "delivery": 1.3},
    "12.12 Sale": {"discount": 2.0, "delivery": 1.3},
    "Eid Collection": {"delivery": 1.5, "availability": 1.3},
    "Summer Lawn": {"fabric": 1.3},
}
BRAND_TOPIC_SHIFT = {
    "Brand C": {"complaint": 4.0, "delivery": 1.4},
    "Brand A": {"praise": 1.2},
    "Brand E": {"price": 0.7},
}

PERSONAS = {
    "discount": 0.15, "delivery": 0.11, "availability": 0.11, "price": 0.15,
    "sizing": 0.09, "fabric": 0.07, "purchase": 0.10, "praise": 0.17, "complaint": 0.05,
}
PERSONA_LOYALTY = 0.65

ANOMALY_TYPES = {
    "viral": 0.006,
    "flop": 0.006,
    "complaint_storm": 0.005,
    "comment_spike": 0.004,
}

NAME_PARTS = ["ayesha", "fatima", "hira", "sana", "maryam", "zainab", "amna", "iqra", "noor", "mehwish",
              "sadia", "rabia", "kiran", "areeba", "hafsa", "anum", "saba", "laiba", "uzma", "bushra"]


def normalised(weights):
    keys = list(weights)
    values = np.array([weights[k] for k in keys], dtype=float)
    return keys, values / values.sum()


def build_catalogue(rng):
    rows = []
    price_band = {"Brand A": 7500, "Brand B": 6200, "Brand C": 5200, "Brand D": 4300, "Brand E": 3400}
    for brand in C.BRANDS:
        for i in range(1, 16):
            pieces = rng.choice(["2-piece", "3-piece"], p=[0.35, 0.65])
            stitched = rng.choice(["Unstitched", "Stitched"], p=[0.7, 0.3])
            price = price_band[brand] * (1.35 if pieces == "3-piece" else 1.0) * (1.25 if stitched == "Stitched" else 1.0)
            price *= rng.uniform(0.85, 1.2)
            rows.append({
                "product_id": f"{brand[-1]}{i:03d}",
                "brand": brand,
                "product_name": f"{rng.choice(['Printed', 'Embroidered', 'Digital Print', 'Jacquard'])} Lawn {pieces.title()}",
                "type": f"{pieces} {stitched.lower()}",
                "price_pkr": int(round(price / 50) * 50),
            })
    return pd.DataFrame(rows)


def topic_mix(content, campaign, brand):
    mix = dict(BASE_TOPIC_MIX)
    for shift in (CONTENT_TOPIC_SHIFT.get(content, {}), CAMPAIGN_TOPIC_SHIFT.get(campaign, {}), BRAND_TOPIC_SHIFT.get(brand, {})):
        for topic, factor in shift.items():
            mix[topic] *= factor
    return mix


def build_posts(rng, catalogue):
    platforms, platform_p = normalised({k: v["weight"] for k, v in C.PLATFORMS.items()})
    contents, content_p = normalised({k: v["weight"] for k, v in C.CONTENT_TYPES.items()})
    campaigns, campaign_p = normalised(C.CAMPAIGNS)
    brands, brand_p = normalised({b: 0.5 + s for b, s in C.BRANDS.items()})
    anomaly_names = list(ANOMALY_TYPES)
    anomaly_p = np.array(list(ANOMALY_TYPES.values()))

    rows = []
    for i in range(C.N_POSTS):
        brand = rng.choice(brands, p=brand_p)
        platform = rng.choice(platforms, p=platform_p)
        content = rng.choice(contents, p=content_p)
        campaign = rng.choice(campaigns, p=campaign_p)
        product = catalogue[catalogue["brand"] == brand].sample(1, random_state=int(rng.integers(1e9))).iloc[0]
        days = int(rng.integers(1, 91))
        pinfo, cinfo = C.PLATFORMS[platform], C.CONTENT_TYPES[content]

        reach = 40000 * C.BRANDS[brand] * pinfo["reach"] * cinfo["reach"] * rng.lognormal(0, 0.45)
        reach *= min(1.0, 0.55 + days / 20)
        if campaign in ("11.11 Sale", "12.12 Sale", "Eid Collection"):
            reach *= 1.2
        anomaly = ""
        u = rng.random()
        if u < anomaly_p.sum():
            anomaly = anomaly_names[int(np.searchsorted(np.cumsum(anomaly_p), u, side="right"))]
        if anomaly == "viral":
            reach *= rng.uniform(5, 9)
        elif anomaly == "flop":
            reach *= rng.uniform(0.06, 0.15)

        like_rate = 0.045 * rng.lognormal(0, 0.25) * (1.15 if content in ("Influencer post", "Eid campaign") else 1.0)
        likes = int(reach * like_rate)
        comment_rate = 0.0045 * cinfo["comment_rate"] * rng.lognormal(0, 0.3)
        price = product["price_pkr"]
        comment_rate *= 1 + max(0, price - 6000) / 12000
        if anomaly == "comment_spike":
            comment_rate *= rng.uniform(6, 10)
        if anomaly == "complaint_storm":
            comment_rate *= rng.uniform(2.5, 4)
        comments = max(1, int(reach * comment_rate))
        shares = int(reach * 0.006 * rng.lognormal(0, 0.4)) if pinfo["has_shares"] else np.nan
        has_views = pinfo["has_views"] == "all" or cinfo["video"]
        views = int(reach * rng.uniform(1.6, 2.4)) if has_views else np.nan

        rows.append({
            "post_id": f"P{i + 1:04d}",
            "brand": brand,
            "platform": platform,
            "campaign": campaign,
            "content_type": content,
            "product_category": C.PRODUCT_CATEGORY,
            "product_id": product["product_id"],
            "likes": likes,
            "comments_count": comments,
            "shares": shares,
            "views": views,
            "days_since_post": days,
            "source": "simulated",
            "collection_date": C.COLLECTION_DATE,
            "injected": anomaly,
        })
    return pd.DataFrame(rows)


def build_commenters(rng):
    personas, persona_p = normalised(PERSONAS)
    users = []
    for i in range(C.N_COMMENTERS):
        name = f"{rng.choice(NAME_PARTS)}_{rng.choice(['k', 's', 'a', 'm', 'r', 'z'])}{int(rng.integers(10, 999))}"
        users.append({"user": f"u{i + 1:04d}_{name}", "persona": rng.choice(personas, p=persona_p),
                      "activity": rng.pareto(1.6) + 1})
    return pd.DataFrame(users)


def fill(template, rng):
    return template.format(city=rng.choice(C.CITIES), size=rng.choice(C.SIZES), days=int(rng.integers(8, 25)))


def build_comments(rng, posts, users):
    languages, language_p = normalised(LANGUAGE_WEIGHTS)
    activity = users["activity"].to_numpy() / users["activity"].sum()
    comment_rows, label_rows = [], []
    n = 0
    for post in posts.itertuples():
        mix = topic_mix(post.content_type, post.campaign, post.brand)
        if post.injected == "complaint_storm":
            mix["complaint"] *= 14
        topics, topic_p = normalised(mix)
        loyalty = 0.2 if post.injected == "complaint_storm" else PERSONA_LOYALTY
        sample = int(np.clip(round(post.comments_count * 0.04), 3, 14))
        authors = rng.choice(len(users), sample, p=activity)
        for a in authors:
            persona = users.at[a, "persona"]
            if rng.random() < loyalty and not (persona == "complaint" and post.injected == "viral"):
                topic = persona
            else:
                topic = rng.choice(topics, p=topic_p)
            language = rng.choice(languages, p=language_p)
            options = [t for t in TEMPLATES[topic] if t[1] == language] or TEMPLATES[topic]
            text = fill(options[int(rng.integers(len(options)))][0], rng)
            n += 1
            comment_rows.append({
                "comment_id": f"C{n:05d}",
                "post_id": post.post_id,
                "user": users.at[a, "user"],
                "comment_text": text,
                "source": "simulated",
            })
            label_rows.append({"comment_id": f"C{n:05d}", "post_id": post.post_id, "generator_topic": topic,
                               "generator_language": language, "commenter_persona": persona,
                               "generator_post_anomaly": post.injected})
    return pd.DataFrame(comment_rows), pd.DataFrame(label_rows)


def main():
    os.makedirs(C.DATA_DIR, exist_ok=True)
    rng = np.random.default_rng(C.RANDOM_STATE)
    catalogue = build_catalogue(rng)
    posts = build_posts(rng, catalogue)
    users = build_commenters(rng)
    comments, labels = build_comments(rng, posts, users)

    catalogue.to_csv(C.CATALOGUE_CSV, index=False, encoding="utf-8-sig")
    posts.drop(columns="injected").to_csv(C.POSTS_CSV, index=False, encoding="utf-8-sig")
    comments.to_csv(C.COMMENTS_CSV, index=False, encoding="utf-8-sig")
    labels.to_csv(C.LABELS_CSV, index=False, encoding="utf-8-sig")
    print(f"posts: {len(posts):,}   comments: {len(comments):,}   commenters: {comments['user'].nunique():,}   "
          f"products: {len(catalogue)}")


if __name__ == "__main__":
    main()
