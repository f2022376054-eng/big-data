# Big Data Projects

Four connected projects. Each project has its own folder, README and code.

| # | Project | Folder | Summary |
|---|---|---|---|
| 1 | YouTube Comment Analysis | [`project1_youtube_comment_analysis`](project1_youtube_comment_analysis) | Collects 200 comments on a futuristic-tech YouTube video and analyses audience response with VADER sentiment, keywords, TF-IDF and LDA topics |
| 2 | Digital Advertising Budget Optimizer | [`project2_ad_budget_optimizer`](project2_ad_budget_optimizer) | Simulated advertising data from 10k to 10 million records, a Pandas vs MapReduce vs Spark comparison, and a sentiment-aware split of Rs. 1 million across five ad platforms |
| 3 | Pakistan Social Audience & Campaign Intelligence Engine | [`project3_audience_intelligence_engine`](project3_audience_intelligence_engine) | Clustering engine and web app for lawn-suit posts and code-mixed (English, Roman Urdu, Urdu) comments: content performance, audience needs, unusual posts, audience segments and recommendations |
| 4 | Automated Product Video Scheduling and YouTube Publishing Platform | [`project4_youtube_video_scheduler`](project4_youtube_video_scheduler) | Web platform to upload product images and videos, store them in Cloudflare R2, connect a YouTube channel with Google OAuth and publish videos automatically at scheduled times |

## How the projects connect

- **Project 1** measures how viewers respond to futuristic gadgets on YouTube.
- **Project 2** takes the seller's side: NovaTech sells those gadgets, and the budget optimizer reuses Project 1's sentiment model as a brand-health signal.
- **Project 3** applies the same comment-analysis foundation to a Pakistani fashion brand, moving from sentiment to clustering of audience needs, segments and unusual campaign patterns.
- **Project 4** automates the publishing side on YouTube, the platform studied in Project 1, so product videos go live on schedule without manual uploads.

## Deploying on Vercel

Projects 3 and 4 each deploy as their own Vercel project from this repository. Import the repository in Vercel and set the **Root Directory**:

| Project | Root Directory | Type |
|---|---|---|
| 3 | `project3_audience_intelligence_engine` | Static website, no settings needed |
| 4 | `project4_youtube_video_scheduler` | Flask app; needs the environment variables listed in its README (Postgres, Cloudflare R2, Google OAuth, cron secret) |
