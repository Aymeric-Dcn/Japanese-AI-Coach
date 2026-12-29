"""
AnkiWeb download (coach/anki/ankiweb.py) with a stand-in for the « anki » package: no network, no AnkiWeb
account needed. Checks what is kept (never the password), when a full download happens, that an upload is
refused, and that data/anki.json points the app's Anki sync to the downloaded collection.
"""

import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

CALLS = []
NEXT = {"required": 0, "new_endpoint": "", "server_message": ""}


class FakeAuth:
    def __init__(self, hkey="", endpoint=None):
        self.hkey, self.endpoint = hkey, endpoint


class FakeOutput:
    NO_CHANGES, NORMAL_SYNC, FULL_SYNC, FULL_DOWNLOAD, FULL_UPLOAD = 0, 1, 2, 3, 4

    def __init__(self):
        self.required = NEXT["required"]
        self.new_endpoint = NEXT["new_endpoint"]
        self.server_message = NEXT["server_message"]
        self.server_media_usn = 0


class FakeCollection:
    def __init__(self, path):
        Path(path).touch()
        CALLS.append(("open", path))

    def sync_login(self, user, password, endpoint):
        CALLS.append(("login", user))
        return FakeAuth("KEY123", "https://sync.example/")

    def sync_collection(self, auth, media):
        CALLS.append(("sync", auth.hkey, auth.endpoint))
        return FakeOutput()

    def close_for_full_sync(self):
        CALLS.append(("close_for_full",))

    def full_upload_or_download(self, *, auth, server_usn, upload):
        CALLS.append(("full", upload))

    def reopen(self, after_full_sync=False):
        CALLS.append(("reopen",))

    def close(self):
        CALLS.append(("close",))


fake = types.ModuleType("anki")
fake.collection = types.ModuleType("anki.collection")
fake.collection.Collection = FakeCollection
fake.sync = types.ModuleType("anki.sync")
fake.sync.SyncAuth, fake.sync.SyncOutput = FakeAuth, FakeOutput
sys.modules.update({"anki": fake, "anki.collection": fake.collection, "anki.sync": fake.sync})

from coach.anki import ankiweb  # noqa: E402


class AnkiWeb(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)
        CALLS.clear()
        NEXT.update(required=FakeOutput.FULL_DOWNLOAD, new_endpoint="", server_message="")

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def test_login_keeps_the_key_not_the_password(self):
        ankiweb.login("me@example.com", "secret", log=lambda m: None)
        state = Path("data/ankiweb.json").read_text()
        self.assertIn("KEY123", state)
        self.assertNotIn("secret", state)
        self.assertIn(("full", False), CALLS)   # first time: the whole collection, downloaded (never uploaded)
        self.assertEqual(json.loads(Path("data/anki.json").read_text())["collection_path"], str(ankiweb.COLLECTION))

    def test_daily_changes_only(self):
        ankiweb.login("me@example.com", "secret", log=lambda m: None)
        CALLS.clear()
        NEXT.update(required=FakeOutput.NO_CHANGES, new_endpoint="https://sync2.example/")
        self.assertEqual(ankiweb.download(log=lambda m: None)["mode"], "changes")
        self.assertNotIn(("full", False), CALLS)
        self.assertEqual(ankiweb.load_state()["endpoint"], "https://sync2.example/")

    def test_upload_is_refused(self):
        ankiweb.save_state({"username": "me", "hkey": "KEY123", "endpoint": ""})
        NEXT.update(required=FakeOutput.FULL_UPLOAD)
        with self.assertRaises(RuntimeError):
            ankiweb.download(log=lambda m: None)
        self.assertNotIn(("full", True), CALLS)
        self.assertIn("no collection", ankiweb.load_state()["last_error"])

    def test_logout_forgets_everything(self):
        ankiweb.login("me@example.com", "secret", log=lambda m: None)
        ankiweb.logout()
        self.assertFalse(Path("data/ankiweb.json").exists())
        self.assertFalse(ankiweb.COLLECTION.exists())


if __name__ == "__main__":
    unittest.main()
