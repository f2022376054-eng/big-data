# Project 4: Automated Product Video Scheduling and YouTube Publishing Platform

**ReelPilot** is a web platform where sellers upload photos of their products from different angles, upload the promotional videos they generated with any external video tool, and schedule those videos to be published to their YouTube channel automatically.

It connects to the earlier projects. Project 1 analysed YouTube audience comments and Project 2 decided how to split NovaTech's advertising budget. This platform automates the YouTube side, publishing product videos at the planned times without manual uploads.

Video generation itself is outside the scope of the project. The platform focuses on video storage, scheduling, automation and YouTube integration.

## Features

| Area | What it does |
|---|---|
| Accounts | Register, log in and log out; passwords are hashed and every form is protected with a CSRF token |
| Products | Product name, SKU, price, video title, description, details and tags, plus multiple images labelled by angle (front, back, sides, close-up...) |
| Video storage | Finished videos and custom thumbnails are stored in **Cloudflare R2** through its S3-compatible API. Previews stream from short-lived presigned URLs |
| Video management | Preview, edit title, description, tags, category, visibility and thumbnail, organise into folders, delete |
| YouTube integration | Google OAuth 2.0 consent flow (`youtube.upload` and `youtube.readonly` scopes) with offline access. Tokens are encrypted with Fernet before they are stored and refreshed automatically |
| Scheduling | Pick a date and time in your own time zone (stored in UTC). Edit, reschedule, cancel or delete scheduled posts, or publish immediately |
| Automatic publishing | An APScheduler background job checks for due uploads every 30 seconds, downloads the video from R2, uploads it to YouTube with a resumable upload, sets the title, description, tags, category, visibility and thumbnail, and saves the YouTube link |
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
| `scheduler.py` | Background scheduler that publishes due videos |
| `config.py` | Settings read from `.env` |
| `templates/`, `static/` | Web pages and styling |

## Setup

### 1. Install

```
pip install -r requirements.txt
copy .env.example .env
```

Set `SECRET_KEY` in `.env` to a long random string.

### 2. Cloudflare R2 (free tier)

1. In the Cloudflare dashboard open **R2** and create a bucket.
2. Under **Manage R2 API Tokens**, create a token with *Object Read & Write* permission for that bucket.
3. Put the account ID, access key ID, secret access key and bucket name into `.env`.

For development without R2, set `STORAGE_BACKEND=local`, and files will be stored in `instance/storage`.

### 3. Google OAuth and the YouTube Data API

1. In Google Cloud Console, create a project and enable **YouTube Data API v3**.
2. Configure the OAuth consent screen (External) and add your Google account as a test user.
3. Create an **OAuth client ID** of type *Web application* with the authorised redirect URI `http://localhost:5000/youtube/callback`.
4. Download the JSON file and save it as `client_secret.json` in this folder.

Google may restrict videos uploaded through an unverified API project to private until the project passes Google's audit, and custom thumbnails need a verified YouTube channel.

### 4. Run

```
python app.py
```

Open http://localhost:5000, create an account, connect your YouTube channel, add a product, upload a video and choose a publishing time. The scheduler runs inside the app process, so keep the app running for scheduled uploads to be published.
