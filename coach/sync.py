"""
Sync between two copies of the app (e.g. an old Linux PC at home and a Raspberry Pi elsewhere): each one
keeps working alone when the other cannot be reached, and they exchange what changed when they can.

What is exchanged (exercises are matched by their key, « tatoeba:1234:で », never by their local id):
  - exercises the other copy does not have (new ones from the generation), and the texts it lacks
    (words, readings, translations);
  - answers (reviews), and the answers undone by hand (review_tombstones);
  - « review today » / suspend / unsuspend done by hand (schedule_actions);
  - « I already know this » on a topic (the most recent wins), exams, the teacher chat, rejected exercises.

The review schedule is not copied: for every exercise whose answers changed, it is computed again from all
its answers in time order (coach/srs.py), so both copies end with the same schedule whatever the order of
the syncs.

Each side sends only what is new since the last exchange (row ids, so the two clocks do not need to agree),
by batches. The other side's ids are kept in data/sync.json, per peer.

    export(db, cursors) → (snapshot, new_cursors, more)     what this copy has after « cursors »
    merge(db, snapshot) → counts                            add what another copy sent
    sync_with(db_path, url)                                 pull then push, with one peer (HTTP)
"""

import datetime
import hashlib
import json
import threading
import urllib.request
from pathlib import Path

from coach import srs, store

STATE_PATH = Path("data") / "sync.json"
BATCH = 400
TABLES = ("exercises", "reviews", "review_tombstones", "schedule_actions", "exams", "messages", "rejected")
LOCK = threading.Lock()   # one merge at a time (both copies may sync with each other at the same moment)
VERSION = 1


# ---------------------------------------------------------------------------
# Keys
# ---------------------------------------------------------------------------

def ensure_keys(db) -> None:
    """Exercises made without a key get one from their content, the same on both copies."""
    rows = db.execute("SELECT id, topic, data FROM exercises WHERE source_key IS NULL").fetchall()
    for r in rows:
        digest = hashlib.sha1((r["topic"] + "\n" + r["data"]).encode("utf-8")).hexdigest()[:16]
        db.execute("UPDATE OR IGNORE exercises SET source_key = ? WHERE id = ?", (f"local:{digest}", r["id"]))
    if rows:
        db.commit()


def _ids(db) -> dict:
    return {r[0]: r[1] for r in db.execute("SELECT source_key, id FROM exercises WHERE source_key IS NOT NULL")}


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def export(db, cursors: dict = None, batch: int = BATCH) -> tuple:
    """Everything added here after « cursors » ({table: last row id already sent}), at most « batch » rows
    per table. Returns (snapshot, new cursors, True if there is more to send)."""
    ensure_keys(db)
    cursors = dict(cursors or {})
    snap = {"version": VERSION, "generated": store.now()}
    new = dict(cursors)
    more = False

    def rows(sql, table):
        nonlocal more
        out = db.execute(sql, (int(cursors.get(table, 0)), batch)).fetchall()
        if len(out) == batch:
            more = True
        if out:
            new[table] = out[-1]["rid"]
        return out

    snap["exercises"] = [{"key": r["source_key"], "topic": r["topic"], "kind": r["kind"],
                          "data": json.loads(r["data"]), "created": r["created"]}
                         for r in rows("SELECT id AS rid, * FROM exercises WHERE id > ? ORDER BY id LIMIT ?", "exercises")]
    snap["reviews"] = [{"key": r["source_key"], "reviewed_at": r["reviewed_at"], "day": r["day"],
                        "correct": r["correct"], "answer": r["answer"] or ""}
                       for r in rows("""SELECT r.id AS rid, r.*, e.source_key FROM reviews r
                                        LEFT JOIN exercises e ON e.id = r.exercise_id
                                        WHERE r.id > ? ORDER BY r.id LIMIT ?""", "reviews") if r["source_key"]]
    snap["review_tombstones"] = [dict(source_key=r["source_key"], reviewed_at=r["reviewed_at"], deleted_at=r["deleted_at"])
                                 for r in rows("SELECT rowid AS rid, * FROM review_tombstones WHERE rowid > ? ORDER BY rowid LIMIT ?",
                                               "review_tombstones")]
    snap["schedule_actions"] = [dict(source_key=r["source_key"], action=r["action"], day=r["day"], at=r["at"])
                                for r in rows("SELECT rowid AS rid, * FROM schedule_actions WHERE rowid > ? ORDER BY rowid LIMIT ?",
                                              "schedule_actions")]
    snap["exams"] = [{k: r[k] for k in ("taken_at", "level", "score", "total", "seconds", "detail")}
                     for r in rows("SELECT id AS rid, * FROM exams WHERE id > ? ORDER BY id LIMIT ?", "exams")]
    snap["messages"] = [{k: r[k] for k in ("conversation", "role", "content", "created")}
                        for r in rows("SELECT id AS rid, * FROM messages WHERE id > ? ORDER BY id LIMIT ?", "messages")]
    snap["rejected"] = [{k: r[k] for k in ("source_key", "reason", "created")}
                        for r in rows("SELECT rowid AS rid, * FROM rejected WHERE rowid > ? ORDER BY rowid LIMIT ?", "rejected")]
    snap["topic_flags"] = [dict(r) for r in db.execute("SELECT topic, known, updated FROM topic_flags")]   # small: always all
    return snap, new, more


# ---------------------------------------------------------------------------
# Merge
# ---------------------------------------------------------------------------

def merge(db, snap: dict) -> dict:
    """Adds what another copy sent. Idempotent: the same snapshot twice changes nothing the second time."""
    from coach import bank_sync
    with LOCK:
        ensure_keys(db)
        counts = {k: 0 for k in ("exercises", "completed", "reviews", "undone", "actions", "flags", "exams",
                                 "messages", "rejected")}
        ids = _ids(db)
        rejected = {r[0] for r in db.execute("SELECT source_key FROM rejected")}
        touched = set()

        for r in snap.get("rejected", []):
            if r["source_key"] in rejected:
                continue
            db.execute("INSERT OR IGNORE INTO rejected VALUES (?, ?, ?)", (r["source_key"], r["reason"], r["created"]))
            rejected.add(r["source_key"])
            i = ids.pop(r["source_key"], None)
            if i is not None:
                db.execute("DELETE FROM schedule WHERE exercise_id = ?", (i,))
                db.execute("DELETE FROM exercises WHERE id = ?", (i,))
            counts["rejected"] += 1

        for e in snap.get("exercises", []):
            key = e["key"]
            if key in rejected:
                continue
            if key in ids:
                counts["completed"] += store.fill_missing(db, key, e["data"], bank_sync.FILLED_FIELDS, commit=False)
                continue
            cur = db.execute("INSERT OR IGNORE INTO exercises (topic, kind, source_key, data, created) VALUES (?, ?, ?, ?, ?)",
                             (e["topic"], e["kind"], key, json.dumps(e["data"], ensure_ascii=False), e["created"]))
            if cur.rowcount:
                ids[key] = cur.lastrowid
                counts["exercises"] += 1

        tomb = {(r[0], r[1]) for r in db.execute("SELECT source_key, reviewed_at FROM review_tombstones")}
        for t in snap.get("review_tombstones", []):
            pair = (t["source_key"], t["reviewed_at"])
            if pair in tomb:
                continue
            db.execute("INSERT OR IGNORE INTO review_tombstones VALUES (?, ?, ?)", (*pair, t["deleted_at"]))
            tomb.add(pair)
            i = ids.get(t["source_key"])
            if i is not None and db.execute("DELETE FROM reviews WHERE exercise_id = ? AND reviewed_at = ?",
                                            (i, t["reviewed_at"])).rowcount:
                touched.add(i)
                counts["undone"] += 1

        for r in snap.get("reviews", []):
            i = ids.get(r["key"])
            if i is None or (r["key"], r["reviewed_at"]) in tomb:
                continue
            if db.execute("SELECT 1 FROM reviews WHERE exercise_id = ? AND reviewed_at = ?", (i, r["reviewed_at"])).fetchone():
                continue
            db.execute("INSERT INTO reviews (exercise_id, reviewed_at, day, correct, answer) VALUES (?, ?, ?, ?, ?)",
                       (i, r["reviewed_at"], r["day"], int(r["correct"]), r["answer"]))
            touched.add(i)
            counts["reviews"] += 1

        for a in snap.get("schedule_actions", []):
            cur = db.execute("INSERT OR IGNORE INTO schedule_actions VALUES (?, ?, ?, ?)",
                             (a["source_key"], a["action"], a["day"], a["at"]))
            if cur.rowcount and a["source_key"] in ids:
                touched.add(ids[a["source_key"]])
                counts["actions"] += 1

        local_flags = {r[0]: (r[1], r[2]) for r in db.execute("SELECT topic, known, updated FROM topic_flags")}
        for f in snap.get("topic_flags", []):
            mine = local_flags.get(f["topic"])
            if mine is None or f["updated"] > mine[1]:
                db.execute("INSERT OR REPLACE INTO topic_flags VALUES (?, ?, ?)", (f["topic"], int(f["known"]), f["updated"]))
                counts["flags"] += mine is None or int(f["known"]) != mine[0]

        for x in snap.get("exams", []):
            if not db.execute("SELECT 1 FROM exams WHERE taken_at = ? AND level = ? AND score = ? AND total = ?",
                              (x["taken_at"], x["level"], x["score"], x["total"])).fetchone():
                db.execute("INSERT INTO exams (taken_at, level, score, total, seconds, detail) VALUES (?, ?, ?, ?, ?, ?)",
                           (x["taken_at"], x["level"], x["score"], x["total"], x["seconds"], x["detail"]))
                counts["exams"] += 1

        for m in snap.get("messages", []):
            if not db.execute("SELECT 1 FROM messages WHERE conversation = ? AND role = ? AND created = ? AND content = ?",
                              (m["conversation"], m["role"], m["created"], m["content"])).fetchone():
                db.execute("INSERT INTO messages (conversation, role, content, created) VALUES (?, ?, ?, ?)",
                           (m["conversation"], m["role"], m["content"], m["created"]))
                counts["messages"] += 1

        keys = {v: k for k, v in ids.items()}
        for i in touched:
            replay(db, i, keys.get(i, ""))
        db.commit()
        return counts


def replay(db, exercise_id: int, key: str) -> None:
    """The review schedule of one exercise, computed again from all its answers and actions in time order."""
    events = [(r["reviewed_at"], "answer", r) for r in
              db.execute("SELECT id, reviewed_at, day, correct FROM reviews WHERE exercise_id = ? ORDER BY reviewed_at, id",
                         (exercise_id,))]
    if key:
        events += [(a["at"], a["action"], a) for a in
                   db.execute("SELECT action, day, at FROM schedule_actions WHERE source_key = ?", (key,))]
    events.sort(key=lambda e: e[0])
    current = db.execute("SELECT suspended FROM schedule WHERE exercise_id = ?", (exercise_id,)).fetchone()
    suspended = current[0] if current else 0
    state = None   # (due, interval, streak, lapses)
    for _, kind, ev in events:
        if kind == "answer":
            prev = json.dumps(dict(zip(("due", "interval", "streak", "lapses"), state))) if state else None
            db.execute("UPDATE reviews SET prev = ? WHERE id = ?", (prev, ev["id"]))
            interval, streak, lapses = srs.next_state(*(state[1:] if state else (0, 0, 0)), bool(ev["correct"]))
            state = (srs.due_date(datetime.date.fromisoformat(ev["day"]), interval), interval, streak, lapses)
        elif kind == "due_today":
            state = (ev["day"],) + (state[1:] if state else (0, 0, 0))
            suspended = 0
        elif kind == "suspend":
            state = state or (ev["day"], 0, 0, 0)
            suspended = 1
        elif kind == "unsuspend":
            suspended = 0
    if state is None:
        db.execute("DELETE FROM schedule WHERE exercise_id = ?", (exercise_id,))   # back to « never seen »
        return
    db.execute("""INSERT INTO schedule (exercise_id, due, interval, streak, lapses, suspended) VALUES (?, ?, ?, ?, ?, ?)
                  ON CONFLICT(exercise_id) DO UPDATE SET due = excluded.due, interval = excluded.interval,
                  streak = excluded.streak, lapses = excluded.lapses, suspended = excluded.suspended""",
               (exercise_id, *state, suspended))


# ---------------------------------------------------------------------------
# With a peer, over HTTP
# ---------------------------------------------------------------------------

def load_state() -> dict:
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def _request(url: str, body: dict = None, timeout: float = 120) -> dict:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET",
                                 headers={"Content-Type": "application/json", "User-Agent": "JapaneseCoach-sync"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def sync_with(db_path, url: str, log=print) -> dict:
    """Pull what the peer has that is new, then push what is new here. Raises on a network error (the
    cursors are only moved forward after a batch went through)."""
    url = url.rstrip("/")
    state = load_state()
    peer = state.setdefault(url, {"pulled": {}, "pushed": {}})
    total = {"in": {}, "out": {}}
    db = store.connect(db_path)
    try:
        for _ in range(500):   # pull, by batches
            answer = _request(f"{url}/api/sync/export", {"cursors": peer["pulled"]})
            counts = merge(db, answer["snapshot"])
            for k, v in counts.items():
                total["in"][k] = total["in"].get(k, 0) + v
            peer["pulled"] = answer["cursors"]
            save_state(state)
            if not answer.get("more"):
                break
        for _ in range(500):   # push, by batches
            snap, cursors, more = export(db, peer["pushed"])
            counts = _request(f"{url}/api/sync/import", {"snapshot": snap})["counts"]
            for k, v in counts.items():
                total["out"][k] = total["out"].get(k, 0) + v
            peer["pushed"] = cursors
            save_state(state)
            if not more:
                break
    finally:
        db.close()
    peer.update(last_ok=store.now(), last_error="", last_counts=total)
    save_state(state)
    got = {k: v for k, v in total["in"].items() if v}
    if got:
        log(f"Sync with {url}: received {got}")
    return total


def note_error(url: str, error: str) -> None:
    state = load_state()
    state.setdefault(url.rstrip("/"), {"pulled": {}, "pushed": {}}).update(last_error=error[:200], last_try=store.now())
    save_state(state)


def status(peers: list) -> list:
    state = load_state()
    return [{"url": p, **{k: state.get(p.rstrip("/"), {}).get(k, "") for k in ("last_ok", "last_error", "last_try")}}
            for p in peers]
