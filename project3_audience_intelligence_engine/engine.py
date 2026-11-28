"""
Pakistan Social Audience & Campaign Intelligence Engine
-------------------------------------------------------
Answers five marketing questions with clustering and anomaly detection:

    Q1  Which content attracts attention?      engagement by content type + K-Means content groups
    Q2  What does the audience want?           TF-IDF (character n-grams) + K-Means comment topics
    Q3  Which marketing patterns are unusual?  robust z-scores within comparable posts + Isolation Forest
    Q4  Which audience needs to address?       K-Means on each commenter's topic profile
    Q5  What should the team do next?          evidence-based recommendations

Outputs (results/):
    comments_enriched.csv   every comment with language, topic, sentiment and purchase intent
    posts_enriched.csv      every post with engagement metrics, content group and anomaly flags
    *.csv                   summary tables for each question
    summary.json            everything the website displays

Website data (web/data/):
    summary.json, comments.json, posts.json   read by the static website in web/

Usage:
    python engine.py
"""

import json
import os
import re
import sys

import numpy as np
import pandas as pd
from scipy.stats import binom
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

import config as C
import text_processing as T

TOPIC_KEYWORDS = {
    "price": ["price", "kitni hai", "how much", "mehnga", "batayein"],
    "discount": ["discount", "sale", "promo", "off hoga", "lagegi"],
    "delivery": ["delivery", "deliver", "charges"],
    "availability": ["available", "stock", "restock", "outlet", "khatam"],
    "sizing": ["size", "chart", "stitched", "length", "fit"],
    "fabric": ["fabric", "kapra", "pure lawn", "dupatta", "fade", "wash", "rang"],
    "purchase": ["order kaise", "inbox", "booking", "chahiye", "want to order", "dm sent", "place an order",
                 "message", "order karna"],
    "praise": ["beautiful", "gorgeous", "love", "stunning", "pyara", "zabardast", "khoobsurat", "acha", "mashallah"],
    "complaint": ["ordered", "waiting", "not delivered", "wrong", "disappointed", "response nahi", "abhi tak", "wapis",
                  "ghatiya", "bura", "jawab", "bakwas", "received", "support"],
}
KEYWORD_RE = {t: re.compile("|".join(r"(?<!\w)" + re.escape(w) for w in words)) for t, words in TOPIC_KEYWORDS.items()}


def load():
    posts = pd.read_csv(C.POSTS_CSV, encoding="utf-8-sig")
    comments = pd.read_csv(C.COMMENTS_CSV, encoding="utf-8-sig")
    catalogue = pd.read_csv(C.CATALOGUE_CSV, encoding="utf-8-sig")
    return posts, comments, catalogue


def choose_k(matrix, k_range, sample_size=6000):
    rng = np.random.default_rng(C.RANDOM_STATE)
    idx = rng.choice(matrix.shape[0], min(sample_size, matrix.shape[0]), replace=False)
    scores = {}
    for k in k_range:
        model = KMeans(n_clusters=k, n_init=5, random_state=C.RANDOM_STATE).fit(matrix)
        scores[k] = silhouette_score(matrix[idx], model.labels_[idx])
    best = max(scores, key=scores.get)
    return best, scores


def keyword_topics(text):
    return [t for t, pattern in KEYWORD_RE.items() if pattern.search(text)]


def cluster_comments(comments):
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=3, sublinear_tf=True)
    matrix = vectorizer.fit_transform(comments["clean_text"])

    hits = comments["clean_text"].apply(keyword_topics)
    seeds = hits.apply(len) == 1
    seed_topic = hits.str[0]
    centres = np.vstack([np.asarray(matrix[(seeds & (seed_topic == t)).to_numpy()].mean(axis=0)) for t in C.TOPICS])
    model = KMeans(n_clusters=len(C.TOPICS), init=centres, n_init=1, random_state=C.RANDOM_STATE).fit(matrix)
    comments["topic_key"] = [C.TOPICS[i] for i in model.labels_]
    comments["topic"] = comments["topic_key"].map(C.TOPIC_LABELS)

    best_k, scores = choose_k(matrix, C.DISCOVERY_K_RANGE)
    discovery = KMeans(n_clusters=best_k, n_init=5, random_state=C.RANDOM_STATE).fit(matrix)
    comments["sub_cluster"] = discovery.labels_

    terms = np.array(vectorizer.get_feature_names_out())
    clusters = []
    for c in range(best_k):
        members = comments[comments["sub_cluster"] == c]
        top = [t.strip() for t in terms[discovery.cluster_centers_[c].argsort()[::-1]] if len(t.strip()) >= 4][:8]
        clusters.append({
            "sub_cluster": int(c),
            "topic": members["topic"].value_counts().idxmax(),
            "topic_purity": round(float(members["topic"].value_counts(normalize=True).iloc[0]), 3),
            "comments": int(len(members)),
            "top_ngrams": ", ".join(dict.fromkeys(top)),
            "examples": " | ".join(members["comment_text"].drop_duplicates().head(4)),
        })
    clusters = pd.DataFrame(clusters).sort_values(["topic", "comments"], ascending=[True, False])
    info = {
        "method": "Seeded K-Means on character n-gram TF-IDF",
        "topics": len(C.TOPICS),
        "seed_comments": int(seeds.sum()),
        "seed_share": round(float(seeds.mean()), 4),
        "discovery_k": int(best_k),
        "discovery_silhouette": {int(k): round(v, 4) for k, v in scores.items()},
    }
    return comments, clusters, info


def enrich_comments(comments):
    analyzer = T.build_analyzer()
    comments["language_type"] = comments["comment_text"].apply(T.language_type)
    comments["clean_text"] = comments["comment_text"].apply(T.normalise)
    comments["sentiment_score"] = comments["comment_text"].apply(lambda t: T.sentiment(analyzer, t))
    comments["sentiment"] = comments["sentiment_score"].apply(T.label_sentiment)
    comments["purchase_intent"] = comments["clean_text"].apply(T.purchase_intent)
    return comments


def post_metrics(posts, comments, catalogue):
    posts = posts.merge(catalogue[["product_id", "price_pkr"]], on="product_id", how="left")
    posts["engagement"] = posts["likes"] + posts["comments_count"] + posts["shares"].fillna(0)
    group_median = posts.groupby(["brand", "platform"])["engagement"].transform("median")
    posts["engagement_index"] = posts["engagement"] / group_median
    posts["comment_ratio"] = posts["comments_count"] / posts["likes"].clip(lower=1)
    posts["view_engagement_rate"] = posts["engagement"] / posts["views"]

    shares = pd.crosstab(comments["post_id"], comments["topic_key"], normalize="index")
    shares = shares.reindex(columns=C.TOPICS, fill_value=0).add_prefix("share_")
    stats = comments.groupby("post_id").agg(
        sampled_comments=("comment_id", "size"),
        avg_sentiment=("sentiment_score", "mean"),
        high_intent_share=("purchase_intent", lambda s: (s == "High intent").mean()),
    )
    return posts.merge(stats, on="post_id", how="left").merge(shares, left_on="post_id", right_index=True, how="left")


def content_analysis(posts):
    by_type = posts.groupby("content_type").agg(
        posts=("post_id", "size"), avg_likes=("likes", "mean"), avg_comments=("comments_count", "mean"),
        avg_shares=("shares", "mean"), avg_views=("views", "mean"), engagement_index=("engagement_index", "median"),
        high_intent_share=("high_intent_share", "mean"), avg_sentiment=("avg_sentiment", "mean"),
    ).sort_values("engagement_index", ascending=False)
    by_platform_type = posts.pivot_table(index="content_type", columns="platform", values="engagement_index", aggfunc="median")
    by_campaign = posts.groupby("campaign").agg(
        posts=("post_id", "size"), engagement_index=("engagement_index", "median"),
        discount_share=("share_discount", "mean"), high_intent_share=("high_intent_share", "mean"),
    ).sort_values("engagement_index", ascending=False)

    features = ["engagement_index", "comment_ratio", "high_intent_share", "share_praise", "share_complaint", "share_discount"]
    X = posts[features].fillna(0).copy()
    X["engagement_index"] = np.log(X["engagement_index"])
    X["comment_ratio"] = np.log(X["comment_ratio"])
    scaled = StandardScaler().fit_transform(X)
    model = KMeans(n_clusters=C.CONTENT_CLUSTERS, n_init=10, random_state=C.RANDOM_STATE).fit(scaled)
    posts["content_group_id"] = model.labels_
    profile = posts.groupby("content_group_id")[features].mean()
    names = {}
    for gid, row in profile.iterrows():
        z = (row - profile.mean()) / profile.std().replace(0, 1)
        top = z.idxmax()
        names[gid] = {
            "engagement_index": "High-attention posts",
            "comment_ratio": "Conversation starters",
            "high_intent_share": "Purchase-intent drivers",
            "share_praise": "Brand-love posts",
            "share_complaint": "Service-issue posts",
            "share_discount": "Deal-seeker magnets",
        }[top]
    seen = {}
    for gid in sorted(names, key=lambda g: -profile.loc[g, "engagement_index"]):
        base = names[gid]
        seen[base] = seen.get(base, 0) + 1
        if seen[base] > 1:
            names[gid] = f"{base} ({seen[base]})"
    posts["content_group"] = posts["content_group_id"].map(names)
    groups = posts.groupby("content_group").agg(
        posts=("post_id", "size"), engagement_index=("engagement_index", "median"),
        comment_ratio=("comment_ratio", "median"), high_intent_share=("high_intent_share", "mean"),
        praise_share=("share_praise", "mean"), complaint_share=("share_complaint", "mean"),
        discount_share=("share_discount", "mean"),
        top_content_type=("content_type", lambda s: s.value_counts().idxmax()),
    ).sort_values("engagement_index", ascending=False)
    return posts, by_type, by_platform_type, by_campaign, groups


def detect_anomalies(posts):
    keys = ["platform", "content_type"]
    posts["z_engagement"] = posts.groupby(keys)["engagement_index"].transform(lambda s: T.robust_z(np.log(s)))
    posts["z_comment_ratio"] = posts.groupby(keys)["comment_ratio"].transform(lambda s: T.robust_z(np.log(s)))
    complaint_rate = (posts["share_complaint"] * posts["sampled_comments"]).sum() / posts["sampled_comments"].sum()
    complaints = (posts["share_complaint"] * posts["sampled_comments"]).round()
    posts["complaint_p_value"] = binom.sf(complaints - 1, posts["sampled_comments"], complaint_rate)
    posts["complaint_surge"] = (posts["complaint_p_value"] < C.COMPLAINT_P_VALUE) & (complaints >= 3)

    features = np.column_stack([
        posts["z_engagement"], posts["z_comment_ratio"],
        posts["share_complaint"].fillna(0), posts["avg_sentiment"].fillna(0),
    ])
    forest = IsolationForest(contamination=C.ANOMALY_CONTAMINATION, random_state=C.RANDOM_STATE).fit(features)
    posts["isolation_score"] = -forest.score_samples(features)
    posts["isolation_flag"] = forest.predict(features) == -1

    def reasons(r):
        out = []
        if r["z_engagement"] >= C.ANOMALY_Z:
            out.append(f"engagement {r['engagement_index']:.1f}x the brand's usual level, far above comparable {C.CONTENT_PLURAL[r['content_type']]}")
        if r["z_engagement"] <= -C.ANOMALY_Z:
            out.append(f"engagement only {r['engagement_index']:.2f}x the brand's usual level")
        if r["z_comment_ratio"] >= C.ANOMALY_Z:
            out.append(f"{r['comment_ratio']:.2f} comments per like, unusually high for this format")
        if r["complaint_surge"]:
            out.append(f"{r['share_complaint']:.0%} of sampled comments are complaints (overall rate {complaint_rate:.0%}, "
                       f"p = {r['complaint_p_value']:.1e})")
        return "; ".join(out)

    posts["anomaly_reason"] = posts.apply(reasons, axis=1)
    posts["is_anomaly"] = (posts["anomaly_reason"] != "") | (posts["isolation_flag"] & (posts["z_engagement"].abs() >= 2))
    posts.loc[posts["is_anomaly"] & (posts["anomaly_reason"] == ""), "anomaly_reason"] = "unusual combination of engagement and comment pattern (Isolation Forest)"

    def kind(r):
        if not r["is_anomaly"]:
            return ""
        if r["complaint_surge"]:
            return "Complaint surge"
        if r["z_comment_ratio"] >= C.ANOMALY_Z:
            return "Comment spike"
        if r["z_engagement"] >= C.ANOMALY_Z:
            return "Breakout post"
        if r["z_engagement"] <= -C.ANOMALY_Z:
            return "Under-performer"
        return "Unusual pattern"

    posts["anomaly_type"] = posts.apply(kind, axis=1)
    cols = ["post_id", "brand", "platform", "campaign", "content_type", "likes", "comments_count", "shares", "views",
            "engagement_index", "comment_ratio", "share_complaint", "avg_sentiment", "anomaly_type", "anomaly_reason",
            "isolation_score"]
    table = posts[posts["is_anomaly"]][cols].sort_values("isolation_score", ascending=False)
    return posts, table


def segment_audience(comments):
    counts = comments.groupby("user").size()
    active = counts[counts >= C.MIN_COMMENTS_PER_USER].index
    profile = pd.crosstab(comments["user"], comments["topic_key"], normalize="index").loc[active]
    profile = profile.reindex(columns=C.TOPICS, fill_value=0)
    best_k, scores = choose_k(profile.to_numpy(), C.SEGMENT_K_RANGE)
    model = KMeans(n_clusters=best_k, n_init=10, random_state=C.RANDOM_STATE).fit(profile.to_numpy())
    centres = pd.DataFrame(model.cluster_centers_, columns=C.TOPICS)

    names = {}
    for sid, row in centres.iterrows():
        top = row.sort_values(ascending=False)
        names[sid] = C.SEGMENT_NAMES[top.index[0]] if top.iloc[0] >= 0.35 else "Mixed-interest browsers"
    used = {}
    for sid in centres.index:
        used[names[sid]] = used.get(names[sid], 0) + 1
        if used[names[sid]] > 1:
            names[sid] = f"{names[sid]} ({used[names[sid]]})"

    users = pd.DataFrame({"user": profile.index, "segment": [names[l] for l in model.labels_]})
    user_stats = comments[comments["user"].isin(active)].groupby("user").agg(
        comments=("comment_id", "size"), avg_sentiment=("sentiment_score", "mean"),
        high_intent=("purchase_intent", lambda s: (s == "High intent").mean()),
    )
    users = users.merge(user_stats, on="user")
    segments = users.groupby("segment").agg(
        commenters=("user", "size"), comments=("comments", "sum"),
        avg_sentiment=("avg_sentiment", "mean"), high_intent_share=("high_intent", "mean"),
    )
    centre_named = centres.rename(index=names)
    segments = segments.join(centre_named.add_prefix("profile_")).sort_values("commenters", ascending=False)
    segments["share_of_active"] = segments["commenters"] / segments["commenters"].sum()
    segments["top_needs"] = centre_named.loc[segments.index].apply(
        lambda r: ", ".join(C.TOPIC_LABELS[t] for t in r.sort_values(ascending=False).index[:3] if r[t] >= 0.1), axis=1)
    return users, segments, {"k": int(best_k), "silhouette": {int(k): round(v, 4) for k, v in scores.items()},
                             "active_commenters": int(len(active)), "all_commenters": int(len(counts))}


def evaluate(comments, users, posts):
    if not os.path.exists(C.LABELS_CSV):
        return {}
    raw = pd.read_csv(C.LABELS_CSV, encoding="utf-8-sig")
    labels = raw.drop(columns="post_id").set_index("comment_id")
    joined = comments.set_index("comment_id").join(labels, how="inner")
    user_persona = joined.groupby("user")["commenter_persona"].first()
    seg = users.set_index("user")["segment"]
    truth = set(raw.loc[raw["generator_post_anomaly"].notna(), "post_id"])
    flagged = set(posts.loc[posts["is_anomaly"], "post_id"])
    hits = len(truth & flagged)
    return {
        "topic_accuracy": round(float((joined["topic_key"] == joined["generator_topic"]).mean()), 4),
        "topic_adjusted_rand": round(float(adjusted_rand_score(joined["generator_topic"], joined["topic_key"])), 4),
        "language_accuracy": round(float((joined["language_type"] == joined["generator_language"]).mean()), 4),
        "segment_adjusted_rand": round(float(adjusted_rand_score(user_persona.loc[seg.index], seg)), 4),
        "anomaly_precision": round(hits / len(flagged), 4) if flagged else 0.0,
        "anomaly_recall": round(hits / len(truth), 4) if truth else 0.0,
    }


def recommendations(posts, by_type, by_campaign, need_share, segments, anomalies, comments):
    recs = []
    best, worst = by_type.index[0], by_type.index[-1]
    recs.append({
        "area": "Content",
        "action": f"Shift creative effort toward {C.CONTENT_PLURAL[best]}",
        "evidence": f"{best} posts reach a median engagement index of {by_type.loc[best, 'engagement_index']:.2f} "
                    f"versus {by_type.loc[worst, 'engagement_index']:.2f} for {C.CONTENT_PLURAL[worst]}.",
    })
    intent_best = by_type.drop(index=best)["high_intent_share"].idxmax()
    recs.append({
        "area": "Content",
        "action": f"Use {C.CONTENT_PLURAL[intent_best]} to drive orders",
        "evidence": f"{by_type.loc[intent_best, 'high_intent_share']:.1%} of comments on {C.CONTENT_PLURAL[intent_best]} show high purchase intent, "
                    f"compared with {by_type['high_intent_share'].min():.1%} on the weakest format.",
    })
    price = need_share.get("Price inquiry", 0)
    recs.append({
        "area": "Customer service",
        "action": "Put the PKR price and stitched/unstitched option in every caption",
        "evidence": f"{price:.0%} of all comments ask for the price; answering it up front removes the most common reason to comment without buying.",
    })
    delivery = need_share.get("Delivery question", 0) + need_share.get("Order complaint", 0)
    complaint_by_brand = posts.groupby("brand")["share_complaint"].mean().sort_values(ascending=False)
    recs.append({
        "area": "Customer service",
        "action": "Publish delivery times by city and set up a quick-reply template for order tracking",
        "evidence": f"{delivery:.0%} of comments are delivery questions or order complaints. Complaints are highest for "
                    f"{complaint_by_brand.index[0]} ({complaint_by_brand.iloc[0]:.0%} of its comments vs "
                    f"{complaint_by_brand.median():.0%} for the median brand).",
    })
    sale = by_campaign.sort_values("discount_share", ascending=False)
    recs.append({
        "area": "Promotions",
        "action": f"Announce discount levels early for {sale.index[0]} and {sale.index[1]}",
        "evidence": f"Discount requests make up {sale['discount_share'].iloc[0]:.0%} of comments on {sale.index[0]} posts; "
                    f"the discount-focused segment is {segments.filter(like='Discount', axis=0)['share_of_active'].sum():.0%} of active commenters.",
    })
    avail = need_share.get("Availability", 0) + need_share.get("Sizing & fit", 0)
    recs.append({
        "area": "Promotions",
        "action": "Show stock status, size chart and city availability in a pinned story highlight",
        "evidence": f"{avail:.0%} of comments ask about availability or sizing.",
    })
    if len(anomalies):
        breakout = anomalies[anomalies["anomaly_type"] == "Breakout post"]
        surge = anomalies[anomalies["anomaly_type"] == "Complaint surge"]
        recs.append({
            "area": "Campaign testing",
            "action": "Study the breakout posts and re-test their format with an A/B split",
            "evidence": f"{len(breakout)} posts performed far above comparable posts "
                        f"(most common format: {breakout['content_type'].mode().iat[0] if len(breakout) else 'n/a'}).",
        })
        if len(surge):
            recs.append({
                "area": "Customer service",
                "action": "Investigate posts with complaint surges before boosting them with paid budget",
                "evidence": f"{len(surge)} posts have significantly more complaints than normal, mostly for "
                            f"{surge['brand'].mode().iat[0]}.",
            })
    roman = (comments["language_type"] != "English").mean()
    recs.append({
        "area": "Campaign testing",
        "action": "Test Roman Urdu captions and replies against English ones",
        "evidence": f"{roman:.0%} of comments are written in Roman Urdu or Urdu script.",
    })
    return pd.DataFrame(recs)


def export_site(summary, comments, posts):
    os.makedirs(C.SITE_DATA_DIR, exist_ok=True)

    def dump(name, obj):
        with open(os.path.join(C.SITE_DATA_DIR, name), "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"),
                      default=lambda o: o.item() if hasattr(o, "item") else str(o))

    comment_cols = ["comment_id", "post_id", "comment_text", "language_type", "topic", "sentiment",
                    "sentiment_score", "purchase_intent"]
    post_cols = ["post_id", "brand", "platform", "campaign", "content_type", "likes", "comments_count", "shares",
                 "views", "days_since_post", "engagement_index", "anomaly_type", "anomaly_reason"]
    c = comments[comment_cols].copy()
    c["sentiment_score"] = c["sentiment_score"].round(3)
    p = posts[post_cols].copy()
    p["engagement_index"] = p["engagement_index"].round(3)
    p[["anomaly_type", "anomaly_reason"]] = p[["anomaly_type", "anomaly_reason"]].fillna("")
    dump("summary.json", summary)
    dump("comments.json", {"columns": comment_cols, "rows": json.loads(c.to_json(orient="values", force_ascii=False))})
    dump("posts.json", {"columns": post_cols, "rows": json.loads(p.to_json(orient="values", force_ascii=False))})


def to_records(df, index_name=None):
    out = df.reset_index() if index_name else df.copy()
    return json.loads(out.to_json(orient="records", force_ascii=False))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    os.makedirs(C.RESULTS_DIR, exist_ok=True)
    print("Loading data")
    posts, comments, catalogue = load()

    print("Processing comments (language, sentiment, purchase intent)")
    comments = enrich_comments(comments)

    print("Q2 clustering comments into topics")
    comments, topic_clusters, topic_model = cluster_comments(comments)
    need_share = comments["topic"].value_counts(normalize=True)

    print("Q1 analysing content performance")
    posts = post_metrics(posts, comments, catalogue)
    posts, by_type, by_platform_type, by_campaign, content_groups = content_analysis(posts)

    print("Q3 detecting unusual posts")
    posts, anomalies = detect_anomalies(posts)

    print("Q4 segmenting the audience")
    users, segments, segment_model = segment_audience(comments)

    print("Q5 generating recommendations")
    recs = recommendations(posts, by_type, by_campaign, need_share, segments, anomalies, comments)
    evaluation = evaluate(comments, users, posts)

    comments.drop(columns=["topic_key"]).to_csv(os.path.join(C.RESULTS_DIR, "comments_enriched.csv"), index=False, encoding="utf-8-sig")
    posts.to_csv(os.path.join(C.RESULTS_DIR, "posts_enriched.csv"), index=False, encoding="utf-8-sig")
    by_type.to_csv(os.path.join(C.RESULTS_DIR, "q1_content_types.csv"), encoding="utf-8-sig")
    content_groups.to_csv(os.path.join(C.RESULTS_DIR, "q1_content_groups.csv"), encoding="utf-8-sig")
    topic_clusters.to_csv(os.path.join(C.RESULTS_DIR, "q2_topic_clusters.csv"), index=False, encoding="utf-8-sig")
    anomalies.to_csv(os.path.join(C.RESULTS_DIR, "q3_anomalies.csv"), index=False, encoding="utf-8-sig")
    segments.to_csv(os.path.join(C.RESULTS_DIR, "q4_segments.csv"), encoding="utf-8-sig")
    users.to_csv(os.path.join(C.RESULTS_DIR, "q4_commenter_segments.csv"), index=False, encoding="utf-8-sig")
    recs.to_csv(os.path.join(C.RESULTS_DIR, "q5_recommendations.csv"), index=False, encoding="utf-8-sig")

    topic_by_type = pd.crosstab(comments.merge(posts[["post_id", "content_type"]], on="post_id")["content_type"],
                                comments.merge(posts[["post_id", "content_type"]], on="post_id")["topic"], normalize="index")
    summary = {
        "overview": {
            "posts": int(len(posts)), "comments": int(len(comments)), "brands": int(posts["brand"].nunique()),
            "commenters": int(comments["user"].nunique()), "product_category": C.PRODUCT_CATEGORY,
            "collection_date": C.COLLECTION_DATE, "source": "simulated",
            "languages": comments["language_type"].value_counts().to_dict(),
            "sentiment": comments["sentiment"].value_counts().to_dict(),
            "platforms": posts["platform"].value_counts().to_dict(),
            "purchase_intent": comments["purchase_intent"].value_counts().to_dict(),
        },
        "q1": {
            "by_type": to_records(by_type.round(4), "content_type"),
            "by_platform_type": to_records(by_platform_type.round(3), "content_type"),
            "by_campaign": to_records(by_campaign.round(4), "campaign"),
            "groups": to_records(content_groups.round(4), "content_group"),
        },
        "q2": {
            "need_share": {k: round(v, 4) for k, v in need_share.items()},
            "clusters": to_records(topic_clusters),
            "model": topic_model,
            "topic_by_type": to_records(topic_by_type.round(4), "content_type"),
            "sentiment_by_topic": to_records(pd.crosstab(comments["topic"], comments["sentiment"], normalize="index").round(4), "topic"),
        },
        "q3": {
            "count": int(len(anomalies)),
            "by_type": anomalies["anomaly_type"].value_counts().to_dict(),
            "posts": to_records(anomalies.round(4)),
            "scatter": to_records(posts[["post_id", "engagement_index", "comment_ratio", "is_anomaly"]].round(4)),
        },
        "q4": {"segments": to_records(segments.round(4), "segment"), "model": segment_model},
        "q5": to_records(recs),
        "evaluation": evaluation,
        "topic_labels": C.TOPIC_LABELS,
    }
    with open(os.path.join(C.RESULTS_DIR, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    export_site(summary, comments, posts)

    print(f"\n{len(posts):,} posts, {len(comments):,} comments")
    print(f"Comment topics: {topic_model['topics']} seeded clusters, {topic_model['discovery_k']} discovered sub-themes")
    for topic, share in need_share.items():
        print(f"  {topic:<20}{share:6.1%}")
    print(f"Content groups: {', '.join(content_groups.index)}")
    print(f"Unusual posts: {len(anomalies)}  {anomalies['anomaly_type'].value_counts().to_dict()}")
    print(f"Audience segments: k = {segment_model['k']}")
    for seg, r in segments.iterrows():
        print(f"  {seg:<32}{r['commenters']:5d} commenters  ({r['share_of_active']:.0%})")
    if evaluation:
        print(f"Evaluation against generator labels: {evaluation}")
    print(f"\nResults written to {C.RESULTS_DIR}")
    print(f"Website data written to {C.SITE_DATA_DIR}")


if __name__ == "__main__":
    main()
