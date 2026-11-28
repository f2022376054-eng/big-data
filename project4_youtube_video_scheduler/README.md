# Project 4: Automated Product Video Scheduling and YouTube Publishing Platform

**ReelPilot** is a web platform where sellers upload photos of their products from different angles, upload the promotional videos they generated with any external video tool, and schedule those videos to be published to their YouTube channel automatically.

It connects to the earlier projects. Project 1 analysed YouTube audience comments and Project 2 decided how to split NovaTech's advertising budget. This platform automates the YouTube side, publishing product videos at the planned times without manual uploads.

Video generation itself is outside the scope of the project. The platform focuses on video storage, scheduling, automation and YouTube integration.

## Features

| Area | What it does |
|---|---|
| Accounts | Register, log in and log out; passwords are hashed and every form is protected with a CSRF token |
| Products | Product name, SKU, price, video title, description, details and tags, plus multiple images labelled by angle (front, back, sides, close-up...) |
| Video storage | Product images, videos and thumbnails are stored in **Cloudflare R2**. The browser uploads files straight to R2 with presigned URLs, so large videos never pass through the web server. Previews stream from short-lived presigned URLs |
| Video management | Preview, edit title, description, tags, category, visibility and thumbnail, organise into folders, delete |
| YouTube integration | Google OAuth 2.0 consent flow (`youtube.upload` and `youtube.readonly` scopes) with offline access. Tokens are encrypted with Fernet before they are stored and refreshed automatically |
| Scheduling | Pick a date and time in your own time zone (stored in UTC). Edit, reschedule, cancel or delete scheduled posts, or publish immediately |
| Automatic publishing | A scheduler checks for due uploads (every 30 seconds when run locally, or through the `/cron/publish` endpoint on Vercel), downloads the video from R2, uploads it to YouTube with a resumable upload, sets the title, description, tags, category, visibility and thumbnail, and saves the YouTube link |
| Reliability | Network and server errors are retried automatically (3 attempts, 5 minutes apart); permanent errors are reported with the reason. Every step is written to an activity log |
| Dashboard | Counts of scheduled, pending, uploading, published, failed and cancelled uploads, upcoming uploads, recent activity with YouTube links, and storage use |

Status flow: `scheduled → pending → uploading → published`, or `failed` (retried if the error is temporary) and `cancelled`.

## Files

| File | Description |
|---|---|
| `app.py` | Flask application and all routes |
| `models.py` | Database models: User, YouTubeAccount, Product, ProductImage, Video, Publication, PublicationLog |
| `storage.py` | Cloudflare R2 storage, with a local-disk option for development |
| `youtube.py` | OAuth flow, token encryption and refresh, channel lookup, video and thumbnail upload |
| `scheduler.py` | Publishes due videos (background job locally, cron endpoint on Vercel) |
| `vercel.json` | Daily Vercel Cron Job; Vercel detects the Flask app in `app.py` automatically |
| `static/uploader.js` | Uploads files from the browser directly to R2 |
| `config.py` | Settings read from `.env` |
| `templates/`, `static/` | Web pages and styling |

## Setup

### Cloudflare R2 (free tier)

1. In the Cloudflare dashboard open **R2** and create a bucket.
2. Under **Manage R2 API Tokens**, create a token with *Object Read & Write* permission for that bucket.
3. Keep the account ID, access key ID, secret access key and bucket name for the environment variables below.
4. In the bucket's **Settings → CORS policy**, allow uploads from the website:

```json
[
  {
    "AllowedOrigins": ["https://your-project.vercel.app", "http://localhost:5000"],
    "AllowedMethods": ["GET", "PUT", "HEAD"],
    "AllowedHeaders": ["*"],
    "MaxAgeSeconds": 3600
  }
]
```

### Google OAuth and the YouTube Data API

1. In Google Cloud Console, create a project and enable **YouTube Data API v3**.
2. Configure the OAuth consent screen (External) and add your Google account as a test user.
3. Create an **OAuth client ID** of type *Web application*. Add the authorised redirect URI `https://your-project.vercel.app/youtube/callback` (and `http://localhost:5000/youtube/callback` for local use).
4. Copy the client ID and client secret into the environment variables below.

Google may restrict videos uploaded through an unverified API project to private until the project passes Google's audit, and custom thumbnails need a verified YouTube channel.

## Deploying on Vercel

1. Create a free Postgres database (for example **Neon** from the Vercel Marketplace, under the project's **Storage** tab). It adds `DATABASE_URL` (or `POSTGRES_URL`) automatically.
2. In Vercel choose **Add New → Project**, import this GitHub repository and set **Root Directory** to `project4_youtube_video_scheduler`. Vercel detects the framework as **Flask**; keep that preset.
3. Add these **Environment Variables**:

| Variable | Value |
|---|---|
| `SECRET_KEY` | A long random string |
| `DATABASE_URL` | Postgres connection string (added automatically by the database integration) |
| `STORAGE_BACKEND` | `r2` |
| `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET` | From Cloudflare R2 |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | From Google Cloud |
| `OAUTH_REDIRECT_URI` | `https://your-project.vercel.app/youtube/callback` |
| `CRON_SECRET` | A long random string, which protects the publishing endpoint |
| `DEFAULT_TIMEZONE` | `Asia/Karachi` (optional) |

4. Click **Deploy**.

### Automatic publishing on Vercel

Vercel runs code only when a request arrives, so publishing is triggered by calling `https://your-project.vercel.app/cron/publish`, authorised with `CRON_SECRET`.

- `vercel.json` registers a Vercel Cron Job that calls it once a day, the most often the free Hobby plan allows.
- For publishing within a minute of the scheduled time, create a free job at [cron-job.org](https://cron-job.org) that calls `https://your-project.vercel.app/cron/publish?key=YOUR_CRON_SECRET` every minute.

Each publishing run is limited by Vercel's function time limit (300 seconds by default), which is enough for typical product videos of up to a few hundred MB.

## Running locally

```
pip install -r requirements.txt
copy .env.example .env
python app.py
```

For local development without R2, set `STORAGE_BACKEND=local` in `.env`, and files will be stored in `instance/storage`. Locally the scheduler runs inside the app process every 30 seconds, and the database is SQLite unless `DATABASE_URL` is set.

Open http://localhost:5000, create an account, connect your YouTube channel, add a product, upload a video and choose a publishing time.
