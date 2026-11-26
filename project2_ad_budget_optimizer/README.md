# Project 2: Digital Advertising Budget Optimizer

It answers one question: **how should NovaTech split its next Rs. 1 million of advertising across Facebook, Instagram, Google, TikTok and YouTube?**

NovaTech is a case-study company selling the futuristic gadgets reviewed in the video analysed in Project 1 (YouTube Comment Analysis, in [`project1_youtube_comment_analysis`](../project1_youtube_comment_analysis)). Project 1 showed what viewers think about these products; this project shows what they buy through ads and where the money should go.

## What it does

1. **Dataset generation**: a simulated advertising dataset at 10,000, 100,000, 1 million and 10 million records. Each record has twelve fields: date, campaign, platform, impressions, clicks, spend, conversions, revenue, age group, gender, city and device. A small share of records is deliberately faulty and gets removed during cleaning.
2. **KPIs**: CTR, CPC, conversion rate, CPA, ROAS and revenue by platform, campaign, audience segment and month.
3. **Engine comparison**: the same cleaning and aggregation job is run with **Pandas**, a **MapReduce** implementation (map tasks write partitioned intermediate files to disk; reduce tasks sum them), and **Apache Spark**. The benchmark measures run time and peak memory and checks that all three return identical KPIs.
4. **Sentiment**: the VADER set-up from Project 1 (slang lexicon and laughter-emoji handling) scores comments on each platform's ads. YouTube uses the 200 real comments collected in Project 1. Google search ads have no comments and stay neutral.
5. **Budget optimizer**: fits a diminishing-returns curve `revenue = a * spend^b` for each platform from daily data, anchors it at the current spend and ROAS, applies the sentiment weight, then searches every split of Rs. 1,000,000 in Rs. 10,000 steps (each platform between 5% and 40%) for the highest return.

## KPI formulas

| Metric | Formula |
|---|---|
| CTR | clicks / impressions |
| CPC | spend / clicks |
| Conversion rate | conversions / clicks |
| CPA | spend / conversions |
| ROAS | revenue / spend |

## Files

| File | Description |
|---|---|
| `config.py` | Platforms, campaigns, dataset sizes and optimizer settings |
| `generate_data.py` | Generates the advertising datasets and the ad-comment dataset |
| `kpis.py` | KPI calculations |
| `engines/pandas_engine.py` | Pandas engine |
| `engines/mapreduce_engine.py` | MapReduce engine |
| `engines/spark_engine.py` | Spark engine |
| `sentiment.py` | Platform sentiment using the Project 1 VADER model |
| `optimizer.py` | Response curves and budget allocation |
| `main.py` | Full analysis: tables, sentiment, budget recommendation and charts |
| `benchmark.py` | Pandas vs MapReduce vs Spark benchmark |
| `data/youtube_comments_project1.csv` | The 200 YouTube comments from Project 1 |
| `data/ad_comments.csv` | Simulated comments on Instagram, Facebook and TikTok ads |
| `data/ad_data_10k.csv` | 10,000-record sample (larger datasets are generated locally) |
| `results/` | Output tables (CSV) |
| `charts/` | Output figures |

## Running

Python 3.10+ is required. Spark also needs Java 8, 11 or 17.

```
pip install -r requirements.txt
python generate_data.py
python main.py
python benchmark.py
```

`python generate_data.py 10k 100k` generates selected sizes only. `python main.py 10m` analyses another dataset (default: 1m). Generating the 10 million record file takes a few minutes and about 900 MB of disk space.

## Results (1 million records)

| Platform | CTR | CPC (Rs.) | Conversion rate | CPA (Rs.) | ROAS |
|---|---|---|---|---|---|
| Google | 3.40% | 27.9 | 4.1% | 681 | 4.26 |
| Instagram | 1.35% | 23.0 | 2.9% | 792 | 3.47 |
| Facebook | 1.10% | 23.6 | 2.6% | 909 | 2.75 |
| YouTube | 0.80% | 30.0 | 2.2% | 1,364 | 2.42 |
| TikTok | 0.95% | 18.9 | 1.4% | 1,353 | 1.70 |
| Overall | 1.26% | 24.7 | 2.8% | 887 | 3.13 |

| Platform | Current split | Recommended split | Amount (Rs.) |
|---|---|---|---|
| Google | 27% | 34% | 340,000 |
| Instagram | 21% | 27% | 270,000 |
| Facebook | 23% | 17% | 170,000 |
| YouTube | 17% | 14% | 140,000 |
| TikTok | 12% | 8% | 80,000 |
