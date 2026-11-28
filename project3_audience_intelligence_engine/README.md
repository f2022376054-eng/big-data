# Project 3: Pakistan Social Audience & Campaign Intelligence Engine

A clustering-based engine and website for a Lahore-based online brand selling **women's lawn suits** on Instagram, TikTok and Facebook. It groups similar audience behaviour, flags unusual posts and turns those findings into marketing decisions.

Project 1 (YouTube Comment Analysis) covered content and sentiment analysis of comments. This project reuses Project 1's VADER set-up, extended with a Roman Urdu and Urdu lexicon, but concentrates on **discovering audience segments and campaign opportunities**.

## The five questions

| # | Question | Method |
|---|---|---|
| Q1 | Which content attracts attention? | Engagement index (likes + comments + shares relative to the same brand and platform) by content type, platform and campaign; K-Means content groups |
| Q2 | What does the audience want? | Character n-gram TF-IDF, seeded K-Means into 9 need topics (price, discount, delivery, availability, sizing, fabric, purchase interest, praise, order complaint), plus an unsupervised K-Means pass (k chosen by silhouette score) that discovers finer sub-themes |
| Q3 | Which marketing patterns are unusual? | Robust z-scores (median and MAD) against posts of the same format and platform, a binomial test for complaint surges, and an Isolation Forest |
| Q4 | Which audience needs should the brand address? | K-Means on each commenter's topic profile (k chosen by silhouette score), producing segments such as discount-focused shoppers, delivery-concerned shoppers and availability seekers |
| Q5 | What should the marketing team do next? | Recommendations for content, promotions, customer service and campaign testing, each generated from the numbers above, with its evidence |

Comments are written in English, Roman Urdu and Urdu script. Character n-grams cope with Roman Urdu spelling variation, and common Urdu-script words are mapped to their Roman Urdu form before vectorising.

## Data

The dataset is **simulated** for a class demonstration, as the project brief allows. Brands are anonymised as Brand A to Brand E, and no figure represents a real brand's measurements. Every record carries `source = simulated` and a collection date.

| File | Contents |
|---|---|
| `data/posts.csv` | Table A: 3,000 posts (post_id, brand, platform, campaign, content_type, product_category, product_id, likes, comments_count, shares, views, days_since_post). Shares are left empty for Instagram, and views are filled in only for video content |
| `data/comments.csv` | Table B: 24,206 collected comments (raw text only; the engine adds language_type, topic, sentiment and purchase_intent) |
| `data/product_catalogue.csv` | 75 lawn-suit products with PKR prices |
| `data/comment_labels.csv` | The generator's own labels. The engine never uses them for analysis, only to measure its accuracy |

To work with real data, replace `posts.csv` and `comments.csv` with records collected through permitted access methods, using the same columns, and keep the source URL, collection date and reuse permissions for each record.

## Model quality (simulated data)

| Check | Result |
|---|---|
| Comment topic accuracy | 95.0% |
| Topic agreement (adjusted Rand index) | 0.93 |
| Language detection accuracy | 100% |
| Audience segment agreement (adjusted Rand index) | 0.80 |
| Unusual-post precision / recall | 69% / 77% |

## Files

| File | Description |
|---|---|
| `config.py` | Brands, platforms, content types, campaigns, topics and model settings |
| `generate_data.py` | Builds the simulated dataset |
| `text_processing.py` | Language detection, normalisation, sentiment and purchase-intent rules |
| `engine.py` | Runs the analysis for all five questions, writes `results/` and exports the website data to `web/data/` |
| `web/` | The website: a static single-page app (`index.html`, `app.js`, `style.css`) that reads `web/data/*.json` |
| `results/` | Output tables (CSV) and `summary.json` |
| `vercel.json` | Vercel settings: serve `web/` as a static site |

## Running locally

```
pip install -r requirements.txt
python generate_data.py
python engine.py
python -m http.server 8000 --directory web
```

Then open http://localhost:8000.

## Deploying on Vercel

The website is static: the analysis runs once on your computer, and Vercel only serves the finished pages and data. No build step or server is needed.

1. In Vercel, choose **Add New → Project** and import this GitHub repository.
2. Set **Root Directory** to `project3_audience_intelligence_engine`.
3. Leave the framework preset as **Other** and click **Deploy**. `vercel.json` already tells Vercel to publish the `web/` folder.

To update the site after changing the data or the model, run `python engine.py` again, commit the updated `web/data/` files and push. Vercel redeploys automatically.
