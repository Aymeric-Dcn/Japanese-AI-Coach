"""
Your Anki collection downloaded from AnkiWeb by the app itself: for a server without Anki (an old Linux PC,
a Raspberry Pi 5…). Anki on your PC and phone keep syncing with AnkiWeb as usual; this copy only reads.

    login(email, password)   once: gets a sync key from AnkiWeb (the password is not kept), then downloads
    download()               every day: fetches the changes since last time (or the whole collection)

The collection is kept in data/anki/collection.anki2, and data/anki.json points the Anki sync of the app
(anki_sync.py) to it. Needs the « anki » Python package (pip install anki): Anki's own engine, no window.
It is never written back to AnkiWeb: if AnkiWeb asks for an upload (its copy is empty), nothing is done.
"""

import json
import shutil
import threading
from pathlib import Path

DIR = Path("data") / "anki"
COLLECTION = DIR / "collection.anki2"
STATE_PATH = Path("data") / "ankiweb.json"
CONFIG_PATH = Path("data") / "anki.json"
LOCK = threading.Lock()


def available() -> bool:
    try:
        import anki.collection  # noqa: F401
        return True
    except Exception:
        return False


def load_state() -> dict:
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def connected() -> bool:
    return bool(load_state().get("hkey"))


def status() -> dict:
    s = load_state()
    return {"available": available(), "connected": bool(s.get("hkey")), "username": s.get("username", ""),
            "last_sync": s.get("last_sync", ""), "last_error": s.get("last_error", ""),
            "running": LOCK.locked()}


def _point_config_here() -> None:
    """data/anki.json: the app's Anki sync reads the downloaded collection."""
    config = {}
    if CONFIG_PATH.exists():
        try:
            config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except ValueError:
            config = {}
    if config.get("collection_path") != str(COLLECTION) or config.get("source", "file") != "file":
        config.update(collection_path=str(COLLECTION), profile=None, source="file")
        CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")


def login(username: str, password: str, log=print) -> dict:
    """Asks AnkiWeb for a sync key (kept in data/ankiweb.json; the password is not), then downloads."""
    from anki.collection import Collection
    with LOCK:
        DIR.mkdir(parents=True, exist_ok=True)
        col = Collection(str(COLLECTION))
        try:
            auth = col.sync_login(username.strip(), password, None)
        finally:
            col.close()
        save_state({"username": username.strip(), "hkey": auth.hkey, "endpoint": auth.endpoint or ""})
    log("AnkiWeb: connected.")
    return download(log)


def logout() -> None:
    """Forgets the sync key and deletes the downloaded collection."""
    with LOCK:
        if STATE_PATH.exists():
            STATE_PATH.unlink()
        shutil.rmtree(DIR, ignore_errors=True)


def download(log=print) -> dict:
    """Gets what changed on AnkiWeb since last time (a full download the first time or after a conflict)."""
    from anki.collection import Collection
    from anki.sync import SyncAuth, SyncOutput
    state = load_state()
    if not state.get("hkey"):
        raise RuntimeError("not connected to AnkiWeb")
    with LOCK:
        DIR.mkdir(parents=True, exist_ok=True)
        auth = SyncAuth(hkey=state["hkey"], endpoint=state.get("endpoint") or None)
        col = Collection(str(COLLECTION))
        mode = "changes"
        try:
            out = col.sync_collection(auth, False)
            if out.new_endpoint:
                state["endpoint"] = out.new_endpoint
                auth = SyncAuth(hkey=state["hkey"], endpoint=out.new_endpoint)
            if out.server_message:
                log(f"AnkiWeb: {out.server_message}")
            need = out.required
            if need == SyncOutput.FULL_UPLOAD:
                raise RuntimeError("AnkiWeb has no collection yet: sync Anki on your PC or phone first")
            if need in (SyncOutput.FULL_SYNC, SyncOutput.FULL_DOWNLOAD):
                mode = "full"
                col.close_for_full_sync()
                col.full_upload_or_download(auth=auth, server_usn=None, upload=False)
                col.reopen(after_full_sync=True)
        except Exception as e:
            state["last_error"] = f"{type(e).__name__}: {e}"[:200]
            save_state(state)
            raise
        finally:
            try:
                col.close()
            except Exception:
                pass
        from coach import store
        state.update(last_sync=store.now(), last_error="")
        save_state(state)
        _point_config_here()
    log(f"AnkiWeb: collection {'downloaded' if mode == 'full' else 'up to date'}.")
    return {"mode": mode}
