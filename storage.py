"""Where uploaded files live: treasure photos and handmade 3D models (owner: A).

On your laptop (and PythonAnywhere) files are saved in the instance folder, as before:
    instance/photos/7.jpg     instance/models/3.glb

On Vercel the disk is wiped on every restart, so when the CLOUDINARY_URL environment variable
is set, files go to Cloudinary instead (see DEPLOY_VERCEL.md). Their web address is kept in the
small stored_files table, so the app knows a file exists without asking Cloudinary every time.

The rest of the app only calls: exists(), save(), delete() and send().
"""

import io
import os

from flask import current_app, redirect, send_from_directory

from models import db

# What kind of file Cloudinary should treat it as: photos are images, .glb models are "raw" files
CLOUD_TYPES = {"photos": "image", "models": "raw"}


class StoredFile(db.Model):
    """A file kept on Cloudinary: kind ("photos" / "models"), its name, and its web address."""

    __tablename__ = "stored_files"
    __table_args__ = (db.UniqueConstraint("kind", "name", name="one_file_per_name"),)
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    url = db.Column(db.String(500), nullable=False)


def use_cloud():
    """True when files go to Cloudinary (the CLOUDINARY_URL environment variable is set)."""
    return bool(os.environ.get("CLOUDINARY_URL", "").strip())


def cloud_public_id(kind, name):
    """The file's name on Cloudinary. Images drop their extension (Cloudinary adds it);
    raw files such as .glb keep it, or the download would have no extension."""
    if CLOUD_TYPES[kind] == "image":
        name = os.path.splitext(name)[0]
    return f"stepquest/{kind}/{name}"


def _folder(kind):
    folder = os.path.join(current_app.instance_path, kind)
    os.makedirs(folder, exist_ok=True)
    return folder


def _record(kind, name):
    return db.session.execute(db.select(StoredFile).where(StoredFile.kind == kind, StoredFile.name == name)
                              ).scalar_one_or_none()


def exists(kind, name):
    if use_cloud():
        return _record(kind, name) is not None
    return os.path.exists(os.path.join(_folder(kind), name))


def save(kind, name, data):
    """Save the bytes. On Cloudinary an upload with the same name replaces the old file."""
    if not use_cloud():
        with open(os.path.join(_folder(kind), name), "wb") as f:
            f.write(data)
        return
    import cloudinary.uploader  # only needed online; reads CLOUDINARY_URL by itself
    result = cloudinary.uploader.upload(io.BytesIO(data), public_id=cloud_public_id(kind, name),
                                        resource_type=CLOUD_TYPES[kind], overwrite=True, invalidate=True)
    record = _record(kind, name) or StoredFile(kind=kind, name=name, url="")
    record.url = result["secure_url"]
    db.session.add(record)
    db.session.commit()


def delete(kind, name):
    if not use_cloud():
        path = os.path.join(_folder(kind), name)
        if os.path.exists(path):
            os.remove(path)
        return
    record = _record(kind, name)
    if record is None:
        return
    import cloudinary.uploader
    cloudinary.uploader.destroy(cloud_public_id(kind, name), resource_type=CLOUD_TYPES[kind], invalidate=True)
    db.session.delete(record)
    db.session.commit()


def send(kind, name, mimetype=None):
    """The response that shows the file: from the instance folder, or a redirect to Cloudinary."""
    if use_cloud():
        record = _record(kind, name)
        return redirect(record.url) if record else ("Not found", 404)
    return send_from_directory(_folder(kind), name, mimetype=mimetype, max_age=0)
