"""
Text handling for code-mixed Pakistani comments (English, Roman Urdu, Urdu script).

    language_type()    script check + Roman Urdu marker words
    normalise()        lower-casing, emoji removal, Urdu-script keyword mapping
    sentiment()        VADER set-up from Project 1, extended with a Roman Urdu and
                       Urdu lexicon so that "bohat pyara" or "ghatiya" are scored
    purchase_intent()  rule-based purchase-intent level
"""

import math
import re

import emoji
import nltk
from nltk.sentiment.vader import SentimentIntensityAnalyzer

import config as C

URDU_SCRIPT_RE = re.compile(r"[؀-ۿ]")
NON_WORD_RE = re.compile(r"[^\w\s؀-ۿ.]")
SPACE_RE = re.compile(r"\s+")

ROMAN_URDU_MARKERS = {
    "hai", "hain", "kya", "kab", "kitne", "kitni", "kitna", "mein", "me", "ye", "kar", "karein", "dein",
    "hogi", "hoga", "bohat", "milega", "nahi", "chahiye", "kaise", "wapis", "kyun", "ki", "ka", "ko",
    "pe", "batayein", "lagegi", "abhi", "tak", "aaya", "acha", "pyara", "zabardast", "khoobsurat",
    "kapra", "rang", "jata", "sirf", "ya", "gaya", "itna", "mehnga", "shamil", "bhi", "raha",
}

URDU_TO_ROMAN = {
    "قیمت": "price", "ڈسکاؤنٹ": "discount", "سیل": "sale", "ڈیلیوری": "delivery", "دستیاب": "available",
    "دوبارہ": "restock", "سائز": "size", "چارٹ": "chart", "کپڑا": "kapra", "لان": "lawn", "آرڈر": "order",
    "خوبصورت": "khoobsurat", "پیارا": "pyara", "ماشاءاللہ": "mashallah", "برا": "bura", "تجربہ": "experience",
    "جواب": "jawab", "سوٹ": "suit", "دن": "din", "کیسے": "kaise", "کرنا": "karna",
}

SLANG_LEXICON = {
    "insane": 1.5, "crazy": 0.5, "goat": 2.0, "dope": 2.0, "lit": 1.5,
    "underrated": 1.5, "fire": 1.0, "sick": 1.5, "haha": 1.5, "ngl": 0.0,
}

ROMAN_URDU_LEXICON = {
    "pyara": 2.2, "pyari": 2.2, "khoobsurat": 2.5, "zabardast": 2.6, "acha": 1.6, "achi": 1.6,
    "behtareen": 2.8, "mashallah": 2.0, "kamaal": 2.4, "bakwas": -2.6, "ghatiya": -2.8, "bura": -2.2,
    "buri": -2.2, "mehnga": -1.2, "fazool": -2.0, "dhoka": -2.6, "waiting": -1.0, "disappointed": -2.2,
    "wapis": -0.8,
}


def language_type(text):
    if URDU_SCRIPT_RE.search(text):
        return "Urdu"
    words = set(re.findall(r"[a-z]+", text.lower()))
    return "Roman Urdu" if words & ROMAN_URDU_MARKERS else "English"


def normalise(text):
    text = emoji.replace_emoji(str(text), replace=" ").lower()
    for urdu, roman in URDU_TO_ROMAN.items():
        text = text.replace(urdu, f" {roman} ")
    text = NON_WORD_RE.sub(" ", text)
    return SPACE_RE.sub(" ", text).strip()


def build_analyzer():
    try:
        nltk.data.find("sentiment/vader_lexicon.zip")
    except LookupError:
        nltk.download("vader_lexicon", quiet=True)
    analyzer = SentimentIntensityAnalyzer()
    analyzer.lexicon.update(SLANG_LEXICON)
    analyzer.lexicon.update(ROMAN_URDU_LEXICON)
    return analyzer


def sentiment(analyzer, text):
    prepared = emoji.demojize(str(text), delimiters=(" ", " ")).replace("_", " ")
    for urdu, roman in URDU_TO_ROMAN.items():
        prepared = prepared.replace(urdu, f" {roman} ")
    prepared = prepared.replace("بہت", " bohat ").replace("نہیں", " nahi ")
    score = analyzer.polarity_scores(prepared)["compound"]
    if re.search(r"\b(nahi|nahin)\b", prepared.lower()) and re.search(r"\b(aaya|mila|deta|dete|kar rahi)\b", prepared.lower()):
        score = min(score, -0.4)
    return score


def label_sentiment(score):
    if score >= C.POSITIVE_THRESHOLD:
        return "Positive"
    if score <= C.NEGATIVE_THRESHOLD:
        return "Negative"
    return "Neutral"


PURCHASE_HIGH = re.compile(r"\b(order|booking|inbox|dm|chahiye|want to order|place an order|sending a message|karna)\b")
PURCHASE_POSSIBLE = re.compile(r"\b(price|kitni|kitne|how much|available|stock|restock|size|stitched|delivery|cash on delivery|discount|sale|promo|off)\b")
POST_PURCHASE = re.compile(r"\b(ordered|received|still waiting|not delivered|abhi tak|wapis|refund|support|customer service)\b")


def purchase_intent(normalised_text):
    if POST_PURCHASE.search(normalised_text):
        return "Post-purchase issue"
    if PURCHASE_HIGH.search(normalised_text):
        return "High intent"
    if PURCHASE_POSSIBLE.search(normalised_text):
        return "Possible inquiry"
    return "No intent"


def robust_z(values):
    median = values.median()
    mad = (values - median).abs().median() * 1.4826
    if mad == 0 or math.isnan(mad):
        return values * 0
    return (values - median) / mad
