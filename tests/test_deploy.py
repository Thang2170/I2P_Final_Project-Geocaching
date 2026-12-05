"""A: running on Vercel: the database address (deploy_config.py) and where uploads go (storage.py).
Cloudinary is always faked here: tests never upload anything for real."""

import io
import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

from flask import Flask

from auth_api import auth_api
from deploy_config import LOCAL_DATABASE, database_uri, engine_options, missing_secret_key
from models import db
from photo_api import photo_api
from treasure_api import treasure_api
from tests import PROJECT_ROOT

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20
NEON = "postgresql://bao:pw@ep-cool-1.ap-southeast-1.aws.neon.tech/neondb?sslmode=require"


class TestDatabaseUri(unittest.TestCase):
    def test_no_setting_means_the_local_sqlite_file(self):
        self.assertEqual(database_uri(""), LOCAL_DATABASE)
        self.assertEqual(database_uri("   "), LOCAL_DATABASE)
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(database_uri(), LOCAL_DATABASE)

    def test_neon_address_uses_psycopg(self):
        self.assertEqual(database_uri(NEON), "postgresql+psycopg://" + NEON[len("postgresql://"):])
        self.assertTrue(database_uri("postgres://u:p@host/db").startswith("postgresql+psycopg://u:p@host/db"))
        self.assertIn("sslmode=require", database_uri(NEON))  # Neon needs an encrypted connection

    def test_read_from_the_environment(self):
        with patch.dict(os.environ, {"DATABASE_URL": NEON}):
            self.assertTrue(database_uri().startswith("postgresql+psycopg://"))

    def test_other_addresses_are_kept(self):
        self.assertEqual(database_uri("sqlite:///other.db"), "sqlite:///other.db")

    def test_engine_options(self):
        self.assertEqual(engine_options(LOCAL_DATABASE), {})
        self.assertTrue(engine_options(database_uri(NEON))["pool_pre_ping"])
        self.assertIsNone(engine_options(database_uri(NEON))["connect_args"]["prepare_threshold"])


class TestSecretKeyOnVercel(unittest.TestCase):
    def test_vercel_without_secret_key_is_a_clear_error(self):
        self.assertIn("SECRET_KEY is not set", missing_secret_key({"VERCEL": "1"}))
        self.assertIn("SECRET_KEY is not set", missing_secret_key({"VERCEL": "1", "SECRET_KEY": "  "}))

    def test_fine_with_a_key_or_off_vercel(self):
        self.assertIsNone(missing_secret_key({"VERCEL": "1", "SECRET_KEY": "x" * 64}))
        self.assertIsNone(missing_secret_key({}))  # a laptop keeps its key in instance/secret_key

    def test_the_app_refuses_to_start_without_it_on_vercel(self):
        from app import _secret_key
        app = Flask(__name__, instance_path=tempfile.mkdtemp())
        with patch.dict(os.environ, {"VERCEL": "1", "SECRET_KEY": ""}):
            with self.assertRaises(RuntimeError):
                _secret_key(app, "postgresql+psycopg://u:p@host/db")


class StorageCase(unittest.TestCase):
    """A throwaway app with photos, like tests/test_photo_api.py."""

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.app = Flask(__name__, root_path=PROJECT_ROOT, instance_path=self.folder)
        self.app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
        self.app.config["SECRET_KEY"] = "test-key"
        db.init_app(self.app)
        for blueprint in (auth_api, treasure_api, photo_api):
            self.app.register_blueprint(blueprint)
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        self.client = self.app.test_client()
        self.client.post("/api/register", json={"username": "bao", "password": "secret1"})
        self.tid = self.client.post("/api/treasures", json={"name": "Library", "lat": 24.79, "lon": 120.99}
                                    ).get_json()["id"]

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()
        shutil.rmtree(self.folder, ignore_errors=True)

    def upload(self, data=PNG):
        return self.client.post(f"/api/treasures/{self.tid}/photo", data={"photo": (io.BytesIO(data), "spot.png")},
                                content_type="multipart/form-data")


class TestLocalStorage(StorageCase):
    def test_without_cloudinary_files_stay_in_the_instance_folder(self):
        with patch.dict(os.environ, {"CLOUDINARY_URL": ""}):
            self.assertEqual(self.upload().status_code, 201)
            self.assertTrue(os.path.exists(os.path.join(self.folder, "photos", f"{self.tid}.png")))
            r = self.client.get(f"/api/treasures/{self.tid}/photo")
            self.assertEqual((r.status_code, r.data), (200, PNG))
            r.close()


class TestCloudStorage(StorageCase):
    def fake_upload(self, data, public_id, resource_type, **options):
        self.uploaded.append((data.read(), public_id, resource_type))
        return {"secure_url": f"https://res.cloudinary.com/demo/{resource_type}/upload/{public_id}"}

    def setUp(self):
        super().setUp()
        self.uploaded = []
        self.env = patch.dict(os.environ, {"CLOUDINARY_URL": "cloudinary://key:secret@demo"})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_photo_goes_to_cloudinary_and_the_page_is_sent_there(self):
        with patch("cloudinary.uploader.upload", side_effect=self.fake_upload):
            self.assertEqual(self.upload().status_code, 201)
        self.assertEqual(self.uploaded, [(PNG, f"stepquest/photos/{self.tid}", "image")])
        self.assertFalse(os.path.exists(os.path.join(self.folder, "photos", f"{self.tid}.png")))  # nothing on disk
        r = self.client.get(f"/api/treasures/{self.tid}/photo")
        self.assertEqual(r.status_code, 302)
        self.assertIn("res.cloudinary.com", r.headers["Location"])

    def test_a_new_photo_replaces_the_old_one(self):
        with patch("cloudinary.uploader.upload", side_effect=self.fake_upload), \
             patch("cloudinary.uploader.destroy") as destroy:
            self.upload()
            jpg = b"\xff\xd8\xff\xe0" + b"\x00" * 20
            self.upload(jpg)
        destroy.assert_called_once_with(f"stepquest/photos/{self.tid}", resource_type="image", invalidate=True)
        self.assertEqual(len(self.uploaded), 2)
        self.assertEqual(self.client.get(f"/api/treasures/{self.tid}/photo").status_code, 302)

    def test_no_photo_is_still_404(self):
        self.assertEqual(self.client.get(f"/api/treasures/{self.tid}/photo").status_code, 404)

    def test_models_keep_their_extension_on_cloudinary(self):
        import storage
        self.assertEqual(storage.cloud_public_id("models", "3.glb"), "stepquest/models/3.glb")
        self.assertEqual(storage.cloud_public_id("photos", "3.png"), "stepquest/photos/3")


class TestSecretKeyOnReadOnlyDisk(unittest.TestCase):
    def test_app_still_starts_when_the_key_file_cant_be_written(self):
        from app import _secret_key
        app = Flask(__name__, instance_path=os.path.join(tempfile.gettempdir(), "stepquest-ro-test"))
        def read_only_disk(path, mode="r", **kwargs):
            # no key file yet, and nothing can be written: like Vercel without SECRET_KEY
            raise OSError("read-only") if "w" in mode else FileNotFoundError(path)

        with patch.dict(os.environ, {"SECRET_KEY": ""}), patch("builtins.open", side_effect=read_only_disk),              patch("os.makedirs"):
            key = _secret_key(app, "postgresql+psycopg://u:p@host/db")
        self.assertGreaterEqual(len(key), 32)


if __name__ == "__main__":
    unittest.main()


class TestSpeedInsights(unittest.TestCase):
    """A: Vercel Speed Insights: the tag only on Vercel, and Vercel's own path not sent to Flask."""

    def page(self, on_vercel):
        from app import create_app
        env = {"VERCEL": "1", "SECRET_KEY": "x" * 64} if on_vercel else {"VERCEL": ""}
        with patch.dict(os.environ, env):
            client = create_app("sqlite:///:memory:").test_client()
        return {path: client.get(path).get_data(as_text=True) for path in ("/login", "/welcome")}

    def test_tag_on_vercel(self):
        for path, html in self.page(True).items():
            with self.subTest(page=path):
                self.assertIn("/_vercel/speed-insights/script.js", html)

    def test_no_tag_on_a_laptop(self):
        for path, html in self.page(False).items():
            with self.subTest(page=path):
                self.assertNotIn("speed-insights", html)

    def test_vercel_paths_are_not_sent_to_flask(self):
        import json
        import re
        with open(os.path.join(PROJECT_ROOT, "vercel.json"), encoding="utf-8") as f:
            source = json.load(f)["rewrites"][0]["source"]
        pattern = re.compile("^" + source + "$")
        self.assertIsNone(pattern.match("/_vercel/speed-insights/script.js"))
        self.assertIsNotNone(pattern.match("/welcome"))
        self.assertIsNotNone(pattern.match("/api/treasures"))
