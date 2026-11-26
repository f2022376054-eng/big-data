"""
Brand-health signal per platform, using the VADER set-up from Project 1
(YouTube Comment Analysis): slang lexicon and laughter-emoji handling.

YouTube is scored from the 200 real comments collected in Project 1.
Instagram, Facebook and TikTok are scored from the simulated ad comments.
Google search ads have no comment section and stay neutral.
"""

import re

import emoji
import nltk
import pandas as pd
from nltk.sentiment.vader import SentimentIntensityAnalyzer

import config as C

URL_RE = re.compile(r"https?://\S+|www\.\S+")
MENTION_RE = re.compile(r"@[\w.-]+")
REPEAT_RE = re.compile(r"(.)\1{2,}")
LAUGH_EMOJI_RE = re.compile("[\U0001F602\U0001F923\U0001F62D\U0001F480☠\U0001F606\U0001F639\U0001F605]")

SLANG_LEXICON = {
    "insane": 1.5, "crazy": 0.5, "goat": 2.0, "dope": 2.0, "lit": 1.5,
    "underrated": 1.5, "fire": 1.0, "sick": 1.5, "haha": 1.5, "ngl": 0.0,
}


def normalise_text(text):
    text = URL_RE.sub(" ", str(text))
    text = MENTION_RE.sub(" ", text)
    text = LAUGH_EMOJI_RE.sub(" haha ", text)
    text = emoji.demojize(text, delimiters=(" ", " ")).replace("_", " ")
    text = REPEAT_RE.sub(r"\1\1", text)
    return re.sub(r"\s+", " ", text).strip()


def build_analyzer():
    try:
        nltk.data.find("sentiment/vader_lexicon.zip")
    except LookupError:
        nltk.download("vader_lexicon", quiet=True)
    analyzer = SentimentIntensityAnalyzer()
    analyzer.lexicon.update(SLANG_LEXICON)
    return analyzer


def label(compound):
    if compound >= C.POSITIVE_THRESHOLD:
        return "Positive"
    if compound <= C.NEGATIVE_THRESHOLD:
        return "Negative"
    return "Neutral"


def load_comments():
    youtube = pd.read_csv(C.PROJECT1_COMMENTS, encoding="utf-8-sig", usecols=["comment_id", "text"])
    youtube.insert(0, "platform", "YouTube")
    ads = pd.read_csv(C.AD_COMMENTS, encoding="utf-8-sig")
    return pd.concat([ads, youtube], ignore_index=True)


def score_comments():
    analyzer = build_analyzer()
    comments = load_comments()
    comments["compound"] = comments["text"].apply(lambda t: analyzer.polarity_scores(normalise_text(t))["compound"])
    comments["sentiment"] = comments["compound"].apply(label)
    return comments


def platform_sentiment(comments):
    shares = pd.crosstab(comments["platform"], comments["sentiment"], normalize="index")
    table = comments.groupby("platform").agg(comments=("compound", "size"), avg_sentiment=("compound", "mean"))
    table = table.join(shares.reindex(columns=["Positive", "Neutral", "Negative"], fill_value=0).add_suffix("_share"))
    table = table.reindex(C.PLATFORMS)
    table.loc["Google", "comments"] = 0
    scored = table["avg_sentiment"].dropna()
    table["sentiment_weight"] = (1 + C.SENTIMENT_WEIGHT * (table["avg_sentiment"] - scored.mean())).fillna(1.0)
    table["effect_on_budget"] = table["sentiment_weight"].apply(
        lambda w: "Small boost" if w > 1.0001 else ("Small penalty" if w < 0.9999 else "No change"))
    return table
