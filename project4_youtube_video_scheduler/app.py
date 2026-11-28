"""
Automated Product Video Scheduling and YouTube Publishing Platform.

Usage:
    python app.py              then open http://localhost:5000
    python app.py 8080         use another port
"""

import os
import secrets
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, available_timezones

from flask import (Flask, abort, flash, jsonify, redirect, render_template, request, send_file, session,
                   url_for)
from flask_login import LoginManager, current_user, login_required, login_user, logout_user
from sqlalchemy import func
from werkzeug.middleware.proxy_fix import ProxyFix

import scheduler
import youtube
from config import INSTANCE_DIR, Config
from models import Product, ProductImage, Publication, User, Video, YouTubeAccount, db, utcnow
from storage import init_storage, new_key, storage

VISIBILITY_OPTIONS = [("private", "Private"), ("unlisted", "Unlisted"), ("public", "Public")]
CATEGORY_OPTIONS = [("26", "Howto & Style"), ("22", "People & Blogs"), ("28", "Science & Technology"),
                    ("24", "Entertainment"), ("2", "Autos & Vehicles")]
IMAGE_ANGLES = ["Front", "Back", "Left side", "Right side", "Top", "Close-up", "In use", "Packaging"]
STATUS_LABELS = {"scheduled": "Scheduled", "pending": "Pending", "uploading": "Uploading", "published": "Published",
                 "failed": "Failed", "cancelled": "Cancelled"}

login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.login_message_category = "info"


def create_app(config=Config):
    app = Flask(__name__)
    app.config.from_object(config)
    if app.config["ON_VERCEL"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    os.makedirs(INSTANCE_DIR, exist_ok=True)
    db.init_app(app)
    login_manager.init_app(app)
    init_storage(app)
    with app.app_context():
        db.create_all()
    register_routes(app)
    return app


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def allowed(filename, extensions):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in extensions


def user_tz():
    name = current_user.timezone if current_user.is_authenticated else Config.DEFAULT_TIMEZONE
    try:
        return ZoneInfo(name)
    except Exception:
        return ZoneInfo("UTC")


def local_to_utc(value):
    local = datetime.strptime(value, "%Y-%m-%dT%H:%M").replace(tzinfo=user_tz())
    return local.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)


def utc_to_local(value):
    if value is None:
        return None
    return value.replace(tzinfo=ZoneInfo("UTC")).astimezone(user_tz())


def owned(model, object_id):
    obj = db.session.get(model, object_id)
    if obj is None or obj.user_id != current_user.id:
        abort(404)
    return obj


def save_upload(file, kind):
    key = new_key(current_user.id, kind, file.filename)
    file.stream.seek(0, os.SEEK_END)
    size = file.stream.tell()
    file.stream.seek(0)
    storage().save(file.stream, key, file.mimetype)
    return key, size


UPLOAD_KINDS = {
    "images": Config.ALLOWED_IMAGE_EXTENSIONS,
    "videos": Config.ALLOWED_VIDEO_EXTENSIONS,
    "thumbnails": {"jpg", "jpeg", "png"},
}


def incoming_files(field, kind):
    items = []
    keys = request.form.getlist(f"{field}_key")
    names = request.form.getlist(f"{field}_name")
    types = request.form.getlist(f"{field}_type")
    prefix = f"users/{current_user.id}/{kind}/"
    for i, key in enumerate(keys):
        if not key.startswith(prefix) or ".." in key or not storage().exists(key):
            continue
        items.append({"key": key, "size": storage().size(key), "file": None,
                      "name": names[i] if i < len(names) else os.path.basename(key),
                      "type": types[i] if i < len(types) else None})
    for file in request.files.getlist(field):
        if file and file.filename:
            file.stream.seek(0, os.SEEK_END)
            size = file.stream.tell()
            file.stream.seek(0)
            items.append({"key": None, "size": size, "file": file, "name": file.filename, "type": file.mimetype})
    return items


def store(item, kind):
    if item["key"]:
        return item["key"], item["size"]
    return save_upload(item["file"], kind)


def discard(item):
    if item["key"]:
        storage().delete(item["key"])


def schedule_video(video, when_utc):
    pub = Publication(video=video, user_id=current_user.id, scheduled_at=when_utc, status="scheduled")
    pub.log(f"Scheduled for {when_utc:%Y-%m-%d %H:%M} UTC")
    db.session.add(pub)
    return pub


def register_routes(app):

    @app.before_request
    def csrf_protect():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_urlsafe(32)
        if request.method == "POST" and request.endpoint not in ("static", "cron_publish"):
            sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
            if not sent or not secrets.compare_digest(sent, session["csrf_token"]):
                abort(400, "Invalid or missing form token. Reload the page and try again.")

    @app.context_processor
    def template_globals():
        return {
            "csrf_token": lambda: session.get("csrf_token", ""),
            "status_labels": STATUS_LABELS,
            "storage_name": app.extensions["storage"].name,
            "media_url": lambda key: storage().url(key) if key else None,
            "local": utc_to_local,
            "storage_warning": app.config.get("STORAGE_WARNING"),
            "temporary_database": app.config["ON_VERCEL"] and app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite"),
        }

    @app.template_filter("filesize")
    def filesize(value):
        value = float(value or 0)
        for unit in ("B", "KB", "MB", "GB"):
            if value < 1024 or unit == "GB":
                return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
            value /= 1024

    @app.template_filter("dt")
    def dt(value, fmt="%d %b %Y, %H:%M"):
        local = utc_to_local(value)
        return local.strftime(fmt) if local else "-"

    @app.errorhandler(413)
    def too_large(_):
        flash(f"The file is larger than the {app.config['MAX_CONTENT_LENGTH'] // (1024 * 1024)} MB upload limit.", "error")
        return redirect(request.referrer or url_for("dashboard"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            if not name or "@" not in email:
                flash("Enter your name and a valid email address.", "error")
            elif len(password) < 8:
                flash("Password must be at least 8 characters.", "error")
            elif password != request.form.get("confirm", ""):
                flash("Passwords do not match.", "error")
            elif User.query.filter_by(email=email).first():
                flash("An account with this email already exists.", "error")
            else:
                user = User(name=name, email=email, timezone=app.config["DEFAULT_TIMEZONE"])
                user.set_password(password)
                db.session.add(user)
                db.session.commit()
                login_user(user)
                flash("Account created. Connect your YouTube channel to start publishing.", "success")
                return redirect(url_for("dashboard"))
        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            user = User.query.filter_by(email=request.form.get("email", "").strip().lower()).first()
            if user and user.check_password(request.form.get("password", "")):
                login_user(user, remember=bool(request.form.get("remember")))
                next_url = request.args.get("next", "")
                return redirect(next_url if next_url.startswith("/") and not next_url.startswith("//") else url_for("dashboard"))
            flash("Incorrect email or password.", "error")
        return render_template("login.html")

    @app.route("/logout", methods=["POST"])
    @login_required
    def logout():
        logout_user()
        return redirect(url_for("login"))

    @app.route("/")
    @login_required
    def dashboard():
        counts = dict(db.session.query(Publication.status, func.count()).filter(Publication.user_id == current_user.id)
                      .group_by(Publication.status).all())
        upcoming = (Publication.query.filter_by(user_id=current_user.id, status="scheduled")
                    .order_by(Publication.scheduled_at).limit(6).all())
        recent = (Publication.query.filter(Publication.user_id == current_user.id,
                                           Publication.status.in_(["published", "failed", "uploading", "pending"]))
                  .order_by(Publication.updated_at.desc()).limit(8).all())
        stats = {
            "products": current_user.products.count(),
            "videos": current_user.videos.count(),
            "storage": db.session.query(func.coalesce(func.sum(Video.size_bytes), 0)).filter(Video.user_id == current_user.id).scalar(),
        }
        return render_template("dashboard.html", counts=counts, upcoming=upcoming, recent=recent, stats=stats,
                               account=current_user.youtube_account)

    @app.route("/products")
    @login_required
    def products():
        items = current_user.products.order_by(Product.created_at.desc()).all()
        return render_template("products.html", products=items)

    @app.route("/products/new", methods=["GET", "POST"])
    @login_required
    def product_new():
        if request.method == "POST":
            product = Product(user_id=current_user.id)
            if not fill_product(product):
                return render_template("product_form.html", product=product, angles=IMAGE_ANGLES)
            db.session.add(product)
            db.session.flush()
            added = add_images(product)
            db.session.commit()
            flash(f"Product saved with {added} image{'s' if added != 1 else ''}.", "success")
            return redirect(url_for("product_detail", product_id=product.id))
        return render_template("product_form.html", product=None, angles=IMAGE_ANGLES)

    def fill_product(product):
        product.name = request.form.get("name", "").strip()
        product.sku = request.form.get("sku", "").strip()
        product.price = request.form.get("price", "").strip()
        product.title = request.form.get("title", "").strip()[:100]
        product.description = request.form.get("description", "").strip()
        product.details = request.form.get("details", "").strip()
        product.tags = request.form.get("tags", "").strip()
        if not product.name:
            flash("Product name is required.", "error")
            return False
        return True

    def add_images(product):
        angles = request.form.getlist("angles")
        position = len(product.images)
        added = 0
        for i, item in enumerate(incoming_files("images", "images")):
            if not allowed(item["name"], app.config["ALLOWED_IMAGE_EXTENSIONS"]):
                discard(item)
                flash(f"{item['name']} skipped: only JPG, PNG and WEBP images are accepted.", "error")
                continue
            key, size = store(item, "images")
            angle = angles[i] if i < len(angles) else ""
            product.images.append(ProductImage(storage_key=key, filename=item["name"], angle=angle,
                                               position=position, size_bytes=size))
            position += 1
            added += 1
        return added

    @app.route("/products/<int:product_id>")
    @login_required
    def product_detail(product_id):
        product = owned(Product, product_id)
        return render_template("product_detail.html", product=product, angles=IMAGE_ANGLES,
                               videos=product.videos.order_by(Video.created_at.desc()).all())

    @app.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
    @login_required
    def product_edit(product_id):
        product = owned(Product, product_id)
        if request.method == "POST":
            if fill_product(product):
                add_images(product)
                db.session.commit()
                flash("Product updated.", "success")
                return redirect(url_for("product_detail", product_id=product.id))
        return render_template("product_form.html", product=product, angles=IMAGE_ANGLES)

    @app.route("/products/<int:product_id>/images", methods=["POST"])
    @login_required
    def product_add_images(product_id):
        product = owned(Product, product_id)
        added = add_images(product)
        db.session.commit()
        flash(f"{added} image{'s' if added != 1 else ''} added.", "success" if added else "error")
        return redirect(url_for("product_detail", product_id=product.id))

    @app.route("/images/<int:image_id>/delete", methods=["POST"])
    @login_required
    def image_delete(image_id):
        image = db.session.get(ProductImage, image_id)
        if image is None or image.product.user_id != current_user.id:
            abort(404)
        product_id = image.product_id
        storage().delete(image.storage_key)
        db.session.delete(image)
        db.session.commit()
        flash("Image removed.", "success")
        return redirect(url_for("product_detail", product_id=product_id))

    @app.route("/products/<int:product_id>/delete", methods=["POST"])
    @login_required
    def product_delete(product_id):
        product = owned(Product, product_id)
        for image in product.images:
            storage().delete(image.storage_key)
        for video in product.videos:
            video.product_id = None
        db.session.delete(product)
        db.session.commit()
        flash("Product deleted. Its videos were kept.", "success")
        return redirect(url_for("products"))

    @app.route("/videos")
    @login_required
    def videos():
        folder = request.args.get("folder", "")
        query = current_user.videos
        if folder:
            query = query.filter(Video.folder == folder)
        items = query.order_by(Video.created_at.desc()).all()
        folders = [f for (f,) in db.session.query(Video.folder).filter(Video.user_id == current_user.id,
                                                                       Video.folder.isnot(None), Video.folder != "")
                   .distinct().order_by(Video.folder)]
        return render_template("videos.html", videos=items, folders=folders, folder=folder)

    @app.route("/videos/upload", methods=["GET", "POST"])
    @login_required
    def video_upload():
        products_list = current_user.products.order_by(Product.name).all()
        if request.method == "POST":
            files = incoming_files("video", "videos")
            thumbs = incoming_files("thumbnail", "thumbnails")
            item = files[0] if files else None
            thumb = thumbs[0] if thumbs else None
            if not item:
                flash("Choose a video file to upload.", "error")
            elif not allowed(item["name"], app.config["ALLOWED_VIDEO_EXTENSIONS"]):
                discard(item)
                flash("Unsupported video format. Use MP4, MOV, WEBM, MKV or AVI.", "error")
            else:
                video = Video(user_id=current_user.id)
                error = fill_video(video)
                if not error and thumb:
                    error = check_thumbnail(thumb)
                if error:
                    flash(error, "error")
                else:
                    key, size = store(item, "videos")
                    video.storage_key, video.size_bytes = key, size
                    video.filename, video.content_type = item["name"], item["type"]
                    if thumb:
                        video.thumbnail_key, _ = store(thumb, "thumbnails")
                    db.session.add(video)
                    when = request.form.get("publish_at", "").strip()
                    if when:
                        schedule_video(video, local_to_utc(when))
                    db.session.commit()
                    flash(f"Video uploaded to {app.extensions['storage'].name}"
                          + (" and scheduled." if when else ". Schedule it when you are ready."), "success")
                    return redirect(url_for("video_detail", video_id=video.id))
        return render_template("video_upload.html", products=products_list, visibility=VISIBILITY_OPTIONS,
                               categories=CATEGORY_OPTIONS, preselect=request.args.get("product", type=int),
                               min_time=min_schedule_value())

    def fill_video(video):
        video.title = request.form.get("title", "").strip()
        video.description = request.form.get("description", "").strip()
        video.tags = ",".join(t.strip() for t in request.form.get("tags", "").split(",") if t.strip())
        video.visibility = request.form.get("visibility", "private")
        video.category_id = request.form.get("category_id", app.config["YOUTUBE_CATEGORY_ID"])
        video.made_for_kids = bool(request.form.get("made_for_kids"))
        video.folder = request.form.get("folder", "").strip() or None
        product_id = request.form.get("product_id", type=int)
        video.product_id = product_id if product_id and owned(Product, product_id) else None
        if not video.title:
            return "A video title is required."
        if len(video.title) > 100:
            return "YouTube titles can be at most 100 characters."
        if "<" in video.title or ">" in video.title:
            return "YouTube titles cannot contain < or >."
        if len(video.description) > 5000:
            return "YouTube descriptions can be at most 5,000 characters."
        if len(video.tags) > 500:
            return "Tags can be at most 500 characters in total."
        if video.visibility not in dict(VISIBILITY_OPTIONS):
            return "Choose a valid visibility setting."
        return None

    def check_thumbnail(thumb):
        if not allowed(thumb["name"], {"jpg", "jpeg", "png"}):
            discard(thumb)
            return "Thumbnails must be JPG or PNG images."
        if thumb["size"] > app.config["MAX_THUMBNAIL_BYTES"]:
            discard(thumb)
            return "Thumbnails must be 2 MB or smaller."
        return None

    def min_schedule_value():
        return (datetime.now(user_tz()) + timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M")

    @app.route("/videos/<int:video_id>")
    @login_required
    def video_detail(video_id):
        video = owned(Video, video_id)
        return render_template("video_detail.html", video=video, visibility=VISIBILITY_OPTIONS,
                               categories=CATEGORY_OPTIONS, products=current_user.products.order_by(Product.name).all(),
                               min_time=min_schedule_value(), account=current_user.youtube_account)

    @app.route("/videos/<int:video_id>/edit", methods=["POST"])
    @login_required
    def video_edit(video_id):
        video = owned(Video, video_id)
        error = fill_video(video)
        thumbs = incoming_files("thumbnail", "thumbnails")
        if not error and thumbs:
            error = check_thumbnail(thumbs[0])
            if not error:
                if video.thumbnail_key:
                    storage().delete(video.thumbnail_key)
                video.thumbnail_key, _ = store(thumbs[0], "thumbnails")
        if error:
            db.session.rollback()
            flash(error, "error")
        else:
            db.session.commit()
            flash("Video details saved. Scheduled uploads will use the new details.", "success")
        return redirect(url_for("video_detail", video_id=video.id))

    @app.route("/videos/<int:video_id>/delete", methods=["POST"])
    @login_required
    def video_delete(video_id):
        video = owned(Video, video_id)
        if any(p.status == "uploading" for p in video.publications):
            flash("This video is uploading to YouTube right now. Try again when it finishes.", "error")
            return redirect(url_for("video_detail", video_id=video.id))
        storage().delete(video.storage_key)
        if video.thumbnail_key:
            storage().delete(video.thumbnail_key)
        db.session.delete(video)
        db.session.commit()
        flash("Video deleted from the platform. Videos already on YouTube are not affected.", "success")
        return redirect(url_for("videos"))

    @app.route("/videos/<int:video_id>/schedule", methods=["POST"])
    @login_required
    def video_schedule(video_id):
        video = owned(Video, video_id)
        if request.form.get("now"):
            when = utcnow()
        else:
            value = request.form.get("publish_at", "").strip()
            if not value:
                flash("Choose a date and time.", "error")
                return redirect(url_for("video_detail", video_id=video.id))
            when = local_to_utc(value)
            if when < utcnow() - timedelta(minutes=1):
                flash("The publishing time is in the past.", "error")
                return redirect(url_for("video_detail", video_id=video.id))
        if current_user.youtube_account is None:
            flash("Scheduled. Connect a YouTube channel before this time or the upload will fail.", "info")
        schedule_video(video, when)
        db.session.commit()
        if request.form.get("now"):
            flash("Queued for publishing. The scheduler will upload it within a few seconds.", "success")
        else:
            flash(f"Scheduled for {utc_to_local(when):%d %b %Y, %H:%M}.", "success")
        return redirect(url_for("video_detail", video_id=video.id))

    @app.route("/schedule")
    @login_required
    def schedule_list():
        status = request.args.get("status", "")
        query = Publication.query.filter_by(user_id=current_user.id)
        if status:
            query = query.filter_by(status=status)
        order = Publication.scheduled_at.asc() if status in ("scheduled", "pending") else Publication.scheduled_at.desc()
        items = query.order_by(order).all()
        counts = dict(db.session.query(Publication.status, func.count()).filter(Publication.user_id == current_user.id)
                      .group_by(Publication.status).all())
        return render_template("schedule.html", publications=items, status=status, counts=counts)

    @app.route("/publications/<int:pub_id>")
    @login_required
    def publication_detail(pub_id):
        pub = owned(Publication, pub_id)
        return render_template("publication.html", pub=pub, min_time=min_schedule_value())

    @app.route("/publications/<int:pub_id>/reschedule", methods=["POST"])
    @login_required
    def publication_reschedule(pub_id):
        pub = owned(Publication, pub_id)
        if pub.status not in ("scheduled", "failed", "cancelled"):
            flash("Only scheduled, failed or cancelled uploads can be rescheduled.", "error")
        else:
            value = request.form.get("publish_at", "").strip()
            if not value:
                flash("Choose a date and time.", "error")
            else:
                pub.scheduled_at = local_to_utc(value)
                pub.status = "scheduled"
                pub.error = None
                pub.next_attempt_at = None
                pub.attempts = 0
                pub.log(f"Rescheduled for {pub.scheduled_at:%Y-%m-%d %H:%M} UTC")
                db.session.commit()
                flash(f"Rescheduled for {utc_to_local(pub.scheduled_at):%d %b %Y, %H:%M}.", "success")
        return redirect(request.referrer or url_for("schedule_list"))

    @app.route("/publications/<int:pub_id>/cancel", methods=["POST"])
    @login_required
    def publication_cancel(pub_id):
        pub = owned(Publication, pub_id)
        if pub.status in ("scheduled", "failed", "pending"):
            pub.status = "cancelled"
            pub.next_attempt_at = None
            pub.log("Cancelled by user")
            db.session.commit()
            flash("Scheduled upload cancelled.", "success")
        else:
            flash("This upload can no longer be cancelled.", "error")
        return redirect(request.referrer or url_for("schedule_list"))

    @app.route("/publications/<int:pub_id>/delete", methods=["POST"])
    @login_required
    def publication_delete(pub_id):
        pub = owned(Publication, pub_id)
        if pub.status == "uploading":
            flash("This upload is in progress and cannot be deleted.", "error")
            return redirect(request.referrer or url_for("schedule_list"))
        db.session.delete(pub)
        db.session.commit()
        flash("Schedule entry deleted.", "success")
        return redirect(url_for("schedule_list"))

    @app.route("/publications/<int:pub_id>/retry", methods=["POST"])
    @login_required
    def publication_retry(pub_id):
        pub = owned(Publication, pub_id)
        if pub.status != "failed":
            flash("Only failed uploads can be retried.", "error")
        else:
            pub.status = "scheduled"
            pub.scheduled_at = utcnow()
            pub.next_attempt_at = None
            pub.attempts = 0
            pub.log("Retry requested by user")
            db.session.commit()
            flash("Queued for another attempt.", "success")
        return redirect(request.referrer or url_for("schedule_list"))

    @app.route("/uploads/presign", methods=["POST"])
    @login_required
    def uploads_presign():
        data = request.get_json(silent=True) or {}
        kind = data.get("kind", "")
        filename = data.get("filename", "")
        content_type = data.get("content_type") or "application/octet-stream"
        if kind not in UPLOAD_KINDS or not allowed(filename, UPLOAD_KINDS[kind]):
            return jsonify({"error": "This file type is not accepted."}), 400
        key = new_key(current_user.id, kind, filename)
        url = storage().presign_put(key, content_type)
        if url is None:
            return jsonify({"direct": False})
        return jsonify({"direct": True, "key": key, "url": url, "content_type": content_type})

    @app.route("/cron/publish", methods=["GET", "POST"])
    def cron_publish():
        secret = app.config["CRON_SECRET"]
        header = request.headers.get("Authorization", "")
        sent = header[7:].strip() if header.startswith("Bearer ") else request.args.get("key", "")
        if not secret or not secrets.compare_digest(sent, secret):
            abort(401)
        processed = scheduler.process_due(app)
        return jsonify({"ok": True, "processed": processed, "time": utcnow().isoformat() + "Z"})

    @app.route("/api/publications")
    @login_required
    def api_publications():
        ids = [int(i) for i in request.args.get("ids", "").split(",") if i.isdigit()]
        query = Publication.query.filter_by(user_id=current_user.id)
        if ids:
            query = query.filter(Publication.id.in_(ids))
        return jsonify([{
            "id": p.id, "status": p.status, "label": STATUS_LABELS[p.status],
            "youtube_url": p.youtube_url, "error": p.error, "attempts": p.attempts,
        } for p in query.all()])

    @app.route("/youtube")
    @login_required
    def youtube_settings():
        zones = sorted(z for z in available_timezones() if "/" in z and not z.startswith(("Etc/", "SystemV/")))
        return render_template("youtube.html", account=current_user.youtube_account,
                               configured=youtube.client_configured(), redirect_uri=app.config["OAUTH_REDIRECT_URI"],
                               zones=zones)

    @app.route("/settings/timezone", methods=["POST"])
    @login_required
    def settings_timezone():
        zone = request.form.get("timezone", "")
        if zone in available_timezones():
            current_user.timezone = zone
            db.session.commit()
            flash(f"Time zone set to {zone}.", "success")
        else:
            flash("Unknown time zone.", "error")
        return redirect(url_for("youtube_settings"))

    @app.route("/youtube/connect")
    @login_required
    def youtube_connect():
        if not youtube.client_configured():
            flash("Google OAuth is not configured yet. Add client_secret.json as described below.", "error")
            return redirect(url_for("youtube_settings"))
        url, state, verifier = youtube.authorization_url()
        session["oauth_state"] = state
        session["oauth_verifier"] = verifier
        return redirect(url)

    @app.route("/youtube/callback")
    @login_required
    def youtube_callback():
        state = session.pop("oauth_state", None)
        verifier = session.pop("oauth_verifier", None)
        if request.args.get("error"):
            flash(f"YouTube connection was not completed: {request.args['error']}.", "error")
            return redirect(url_for("youtube_settings"))
        if not state or request.args.get("state") != state:
            flash("The authorisation response did not match this session. Please try again.", "error")
            return redirect(url_for("youtube_settings"))
        try:
            credentials = youtube.exchange_code(state, request.url, verifier)
            info = youtube.channel_info(credentials)
        except youtube.YouTubeError as exc:
            flash(str(exc), "error")
            return redirect(url_for("youtube_settings"))
        except Exception as exc:
            flash(f"Could not connect to YouTube: {exc}", "error")
            return redirect(url_for("youtube_settings"))
        account = current_user.youtube_account or YouTubeAccount(user_id=current_user.id)
        account.encrypted_credentials = youtube.encrypt_credentials(credentials)
        account.channel_id = info["channel_id"]
        account.channel_title = info["channel_title"]
        account.channel_thumbnail = info["channel_thumbnail"]
        db.session.add(account)
        db.session.commit()
        flash(f"Connected to YouTube channel “{info['channel_title']}”.", "success")
        return redirect(url_for("youtube_settings"))

    @app.route("/youtube/disconnect", methods=["POST"])
    @login_required
    def youtube_disconnect():
        account = current_user.youtube_account
        if account:
            youtube.revoke(account)
            db.session.delete(account)
            db.session.commit()
            flash("YouTube channel disconnected and access revoked.", "success")
        return redirect(url_for("youtube_settings"))

    @app.route("/media/<path:key>")
    @login_required
    def media(key):
        if not key.startswith(f"users/{current_user.id}/") or app.config["STORAGE_BACKEND"] == "r2":
            abort(404)
        try:
            path = storage().path(key)
        except ValueError:
            abort(404)
        if not os.path.exists(path):
            abort(404)
        return send_file(path, conditional=True)


app = create_app()

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    scheduler.start(app)
    app.run(debug=False, port=port, use_reloader=False)
