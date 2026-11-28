"""
Background scheduler. Every few seconds it looks for publications whose
scheduled time has passed and uploads them to YouTube without any user action.

Status flow:  scheduled -> pending -> uploading -> published
                                               \-> failed (retried up to MAX_UPLOAD_ATTEMPTS)
"""

import logging
import os
import tempfile
import threading
from datetime import timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import and_, or_

import youtube
from models import Publication, db, utcnow
from storage import storage

log = logging.getLogger("scheduler")
_lock = threading.Lock()


def due_publications():
    now = utcnow()
    return Publication.query.filter(or_(
        and_(Publication.status == "scheduled", Publication.scheduled_at <= now),
        and_(Publication.status == "failed", Publication.next_attempt_at.isnot(None), Publication.next_attempt_at <= now),
    )).order_by(Publication.scheduled_at).all()


def process_due(app):
    if not _lock.acquire(blocking=False):
        return 0
    try:
        with app.app_context():
            due = due_publications()
            for pub in due:
                pub.status = "pending"
                pub.next_attempt_at = None
                pub.log("Scheduled time reached; queued for upload")
            db.session.commit()
            ids = [pub.id for pub in due]
            for publication_id in ids:
                publish(app, publication_id)
            return len(ids)
    finally:
        _lock.release()


def publish(app, publication_id):
    pub = db.session.get(Publication, publication_id)
    if pub is None or pub.status not in ("pending", "scheduled", "failed"):
        return
    video = pub.video
    account = video.owner.youtube_account
    pub.attempts = (pub.attempts or 0) + 1
    pub.started_at = utcnow()
    pub.error = None

    if account is None:
        fail(pub, "No YouTube channel is connected to this account.", retryable=False)
        return

    pub.status = "uploading"
    pub.log(f"Upload attempt {pub.attempts} started")
    db.session.commit()

    workdir = tempfile.mkdtemp(prefix="publish_")
    try:
        credentials = youtube.fresh_credentials(account)
        db.session.commit()

        video_path = os.path.join(workdir, "video" + os.path.splitext(video.storage_key)[1])
        storage().download(video.storage_key, video_path)
        thumbnail_path = None
        if video.thumbnail_key:
            thumbnail_path = os.path.join(workdir, "thumb" + os.path.splitext(video.thumbnail_key)[1])
            storage().download(video.thumbnail_key, thumbnail_path)

        result = youtube.upload_video(
            credentials,
            video_path,
            {
                "title": video.title,
                "description": video.description,
                "tags": video.tag_list,
                "category_id": video.category_id,
                "visibility": video.visibility,
                "made_for_kids": video.made_for_kids,
                "content_type": video.content_type,
            },
            thumbnail_path,
        )
        pub.status = "published"
        pub.youtube_video_id = result["video_id"]
        pub.youtube_url = result["url"]
        pub.published_at = utcnow()
        pub.warning = result["warning"]
        pub.log(f"Published to YouTube as {result['video_id']} ({result['privacy']})")
        if result["warning"]:
            pub.log(result["warning"], level="warning")
        db.session.commit()
    except youtube.YouTubeError as exc:
        fail(pub, str(exc), retryable=exc.retryable)
    except Exception as exc:
        log.exception("Publication %s failed", publication_id)
        fail(pub, f"Unexpected error: {exc}", retryable=True)
    finally:
        for name in os.listdir(workdir):
            try:
                os.remove(os.path.join(workdir, name))
            except OSError:
                pass
        try:
            os.rmdir(workdir)
        except OSError:
            pass


def fail(pub, message, retryable):
    from flask import current_app
    max_attempts = current_app.config["MAX_UPLOAD_ATTEMPTS"]
    pub.status = "failed"
    pub.error = message
    if retryable and pub.attempts < max_attempts:
        pub.next_attempt_at = utcnow() + timedelta(minutes=current_app.config["RETRY_DELAY_MINUTES"])
        pub.log(f"Attempt {pub.attempts} failed: {message}. Retrying at {pub.next_attempt_at:%H:%M} UTC", level="error")
    else:
        pub.next_attempt_at = None
        pub.log(f"Upload failed: {message}", level="error")
    db.session.commit()


def start(app):
    if not app.config["SCHEDULER_ENABLED"]:
        return None
    scheduler = BackgroundScheduler(daemon=True, timezone="UTC")
    scheduler.add_job(process_due, "interval", seconds=app.config["SCHEDULER_INTERVAL_SECONDS"], args=[app],
                      id="publish-due-videos", max_instances=1, coalesce=True, next_run_time=utcnow())
    scheduler.start()
    app.extensions["scheduler"] = scheduler
    return scheduler
