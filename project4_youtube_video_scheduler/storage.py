"""
File storage for product images, videos and thumbnails.

    R2Storage     Cloudflare R2 through its S3-compatible API (production)
    LocalStorage  files on local disk (development without R2 credentials)
"""

import os
import shutil
import uuid

from flask import current_app, url_for
from werkzeug.utils import secure_filename


def new_key(user_id, kind, filename):
    ext = os.path.splitext(secure_filename(filename))[1].lower()
    return f"users/{user_id}/{kind}/{uuid.uuid4().hex}{ext}"


class R2Storage:
    name = "Cloudflare R2"

    def __init__(self, config):
        import boto3
        from botocore.config import Config as BotoConfig

        missing = [k for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET") if not config.get(k)]
        if missing:
            raise RuntimeError(f"Cloudflare R2 is not configured; missing {', '.join(missing)}")
        self.bucket = config["R2_BUCKET"]
        self.expiry = config["R2_URL_EXPIRY_SECONDS"]
        self.client = boto3.client(
            "s3",
            endpoint_url=f"https://{config['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
            aws_access_key_id=config["R2_ACCESS_KEY_ID"],
            aws_secret_access_key=config["R2_SECRET_ACCESS_KEY"],
            region_name="auto",
            config=BotoConfig(signature_version="s3v4", retries={"max_attempts": 3}),
        )

    def save(self, fileobj, key, content_type=None):
        extra = {"ContentType": content_type} if content_type else {}
        self.client.upload_fileobj(fileobj, self.bucket, key, ExtraArgs=extra)

    def url(self, key):
        return self.client.generate_presigned_url(
            "get_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=self.expiry)

    def presign_put(self, key, content_type):
        return self.client.generate_presigned_url(
            "put_object", Params={"Bucket": self.bucket, "Key": key, "ContentType": content_type},
            ExpiresIn=self.expiry)

    def exists(self, key):
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except Exception:
            return False

    def download(self, key, path):
        self.client.download_file(self.bucket, key, path)

    def delete(self, key):
        self.client.delete_object(Bucket=self.bucket, Key=key)

    def size(self, key):
        return self.client.head_object(Bucket=self.bucket, Key=key)["ContentLength"]


class LocalStorage:
    name = "Local disk"

    def __init__(self, config):
        self.root = config["LOCAL_STORAGE_DIR"]
        os.makedirs(self.root, exist_ok=True)

    def path(self, key):
        full = os.path.abspath(os.path.join(self.root, key))
        if not full.startswith(os.path.abspath(self.root)):
            raise ValueError("invalid storage key")
        return full

    def save(self, fileobj, key, content_type=None):
        full = self.path(key)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as out:
            shutil.copyfileobj(fileobj, out, length=1024 * 1024)

    def url(self, key):
        return url_for("media", key=key)

    def presign_put(self, key, content_type):
        return None

    def exists(self, key):
        return os.path.exists(self.path(key))

    def download(self, key, path):
        shutil.copyfile(self.path(key), path)

    def delete(self, key):
        try:
            os.remove(self.path(key))
        except FileNotFoundError:
            pass

    def size(self, key):
        return os.path.getsize(self.path(key))


def init_storage(app):
    app.config["STORAGE_WARNING"] = None
    if app.config["STORAGE_BACKEND"] == "r2":
        try:
            app.extensions["storage"] = R2Storage(app.config)
            return
        except RuntimeError as exc:
            app.config["STORAGE_WARNING"] = f"{exc}. Files are being stored temporarily on the server instead."
    app.extensions["storage"] = LocalStorage(app.config)


def storage():
    return current_app.extensions["storage"]
