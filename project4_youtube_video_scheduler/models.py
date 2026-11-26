"""
Database models.
"""

from datetime import datetime, timezone

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    timezone = db.Column(db.String(64), nullable=False, default="Asia/Karachi")
    created_at = db.Column(db.DateTime, default=utcnow)

    products = db.relationship("Product", backref="owner", cascade="all, delete-orphan", lazy="dynamic")
    videos = db.relationship("Video", backref="owner", cascade="all, delete-orphan", lazy="dynamic")
    youtube_account = db.relationship("YouTubeAccount", backref="owner", uselist=False, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class YouTubeAccount(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), unique=True, nullable=False)
    channel_id = db.Column(db.String(64))
    channel_title = db.Column(db.String(255))
    channel_thumbnail = db.Column(db.String(512))
    encrypted_credentials = db.Column(db.Text, nullable=False)
    connected_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    sku = db.Column(db.String(80))
    price = db.Column(db.String(60))
    title = db.Column(db.String(100))
    description = db.Column(db.Text)
    details = db.Column(db.Text)
    tags = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    images = db.relationship("ProductImage", backref="product", cascade="all, delete-orphan",
                             order_by="ProductImage.position")
    videos = db.relationship("Video", backref="product", lazy="dynamic")


class ProductImage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False, index=True)
    storage_key = db.Column(db.String(512), nullable=False)
    filename = db.Column(db.String(255))
    angle = db.Column(db.String(60))
    position = db.Column(db.Integer, default=0)
    size_bytes = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=utcnow)


class Video(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), index=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    tags = db.Column(db.String(500))
    visibility = db.Column(db.String(20), nullable=False, default="private")
    category_id = db.Column(db.String(10), default="26")
    made_for_kids = db.Column(db.Boolean, default=False)
    storage_key = db.Column(db.String(512), nullable=False)
    filename = db.Column(db.String(255))
    content_type = db.Column(db.String(100))
    size_bytes = db.Column(db.BigInteger)
    thumbnail_key = db.Column(db.String(512))
    folder = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    publications = db.relationship("Publication", backref="video", cascade="all, delete-orphan",
                                   order_by="Publication.scheduled_at.desc()")

    @property
    def tag_list(self):
        return [t.strip() for t in (self.tags or "").split(",") if t.strip()]

    @property
    def latest_publication(self):
        return self.publications[0] if self.publications else None


class Publication(db.Model):
    STATUSES = ("scheduled", "pending", "uploading", "published", "failed", "cancelled")

    id = db.Column(db.Integer, primary_key=True)
    video_id = db.Column(db.Integer, db.ForeignKey("video.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    scheduled_at = db.Column(db.DateTime, nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="scheduled", index=True)
    attempts = db.Column(db.Integer, default=0)
    next_attempt_at = db.Column(db.DateTime)
    youtube_video_id = db.Column(db.String(32))
    youtube_url = db.Column(db.String(255))
    error = db.Column(db.Text)
    warning = db.Column(db.Text)
    started_at = db.Column(db.DateTime)
    published_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    logs = db.relationship("PublicationLog", backref="publication", cascade="all, delete-orphan",
                           order_by="PublicationLog.created_at")

    def log(self, message, level="info"):
        self.logs.append(PublicationLog(message=message, level=level))


class PublicationLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    publication_id = db.Column(db.Integer, db.ForeignKey("publication.id"), nullable=False, index=True)
    level = db.Column(db.String(10), default="info")
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
