"""
Web application for the Pakistan Social Audience & Campaign Intelligence Engine.

Usage:
    python generate_data.py
    python engine.py
    python app.py              then open http://127.0.0.1:5000
    python app.py 8080         use another port
"""

import json
import os
import sys

import pandas as pd
from flask import Flask, abort, render_template, request

import config as C

app = Flask(__name__)

SUMMARY_PATH = os.path.join(C.RESULTS_DIR, "summary.json")
COMMENTS_PATH = os.path.join(C.RESULTS_DIR, "comments_enriched.csv")
POSTS_PATH = os.path.join(C.RESULTS_DIR, "posts_enriched.csv")

PAGES = [
    ("overview", "Overview", None),
    ("content", "Which content attracts attention?", "Q1"),
    ("needs", "What does the audience want?", "Q2"),
    ("anomalies", "Which patterns are unusual?", "Q3"),
    ("segments", "Which audience needs to address?", "Q4"),
    ("recommendations", "What should we do next?", "Q5"),
    ("comments", "Comment explorer", None),
]

_cache = {}


def data():
    mtime = os.path.getmtime(SUMMARY_PATH)
    if _cache.get("mtime") != mtime:
        with open(SUMMARY_PATH, encoding="utf-8") as f:
            _cache["summary"] = json.load(f)
        _cache["comments"] = pd.read_csv(COMMENTS_PATH, encoding="utf-8-sig")
        _cache["posts"] = pd.read_csv(POSTS_PATH, encoding="utf-8-sig")
        _cache["mtime"] = mtime
    return _cache["summary"], _cache["comments"], _cache["posts"]


@app.context_processor
def navigation():
    return {"pages": PAGES, "topic_labels": C.TOPIC_LABELS}


@app.route("/")
def overview():
    summary, _, _ = data()
    return render_template("overview.html", s=summary, active="overview")


@app.route("/content")
def content():
    summary, _, _ = data()
    return render_template("content.html", s=summary, active="content")


@app.route("/needs")
def needs():
    summary, _, _ = data()
    return render_template("needs.html", s=summary, active="needs")


@app.route("/anomalies")
def anomalies():
    summary, _, _ = data()
    return render_template("anomalies.html", s=summary, active="anomalies")


@app.route("/segments")
def segments():
    summary, _, _ = data()
    return render_template("segments.html", s=summary, active="segments")


@app.route("/recommendations")
def recommendations():
    summary, _, _ = data()
    return render_template("recommendations.html", s=summary, active="recommendations")


@app.route("/posts/<post_id>")
def post_detail(post_id):
    _, comments, posts = data()
    match = posts[posts["post_id"] == post_id]
    if match.empty:
        abort(404)
    post = match.iloc[0].to_dict()
    rows = comments[comments["post_id"] == post_id].to_dict("records")
    return render_template("post.html", post=post, comments=rows, active="anomalies")


@app.route("/comments")
def comment_explorer():
    _, comments, posts = data()
    filters = {k: request.args.get(k, "") for k in ("topic", "language_type", "sentiment", "purchase_intent", "brand", "q")}
    df = comments.merge(posts[["post_id", "brand", "platform", "content_type"]], on="post_id", how="left")
    for column in ("topic", "language_type", "sentiment", "purchase_intent", "brand"):
        if filters[column]:
            df = df[df[column] == filters[column]]
    if filters["q"]:
        df = df[df["comment_text"].str.contains(filters["q"], case=False, regex=False, na=False)]
    page = max(1, request.args.get("page", 1, type=int))
    per_page = 50
    total = len(df)
    rows = df.iloc[(page - 1) * per_page: page * per_page].to_dict("records")
    options = {
        "topic": sorted(comments["topic"].dropna().unique()),
        "language_type": sorted(comments["language_type"].unique()),
        "sentiment": ["Positive", "Neutral", "Negative"],
        "purchase_intent": sorted(comments["purchase_intent"].unique()),
        "brand": sorted(posts["brand"].unique()),
    }
    args = {k: v for k, v in filters.items() if v}
    return render_template("comments.html", rows=rows, total=total, page=page, pages_count=max(1, -(-total // per_page)),
                           filters=filters, options=options, args=args, active="comments")


@app.template_filter("pct")
def pct(value, digits=0):
    try:
        return f"{float(value) * 100:.{digits}f}%"
    except (TypeError, ValueError):
        return "-"


@app.template_filter("num")
def num(value, digits=0):
    try:
        if pd.isna(value):
            return "-"
        return f"{float(value):,.{digits}f}"
    except (TypeError, ValueError):
        return "-"


if __name__ == "__main__":
    if not os.path.exists(SUMMARY_PATH):
        sys.exit("No results found. Run: python generate_data.py  then  python engine.py")
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    app.run(debug=False, port=port)
