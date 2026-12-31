"""
Your own pages: HTML revision sheets (a lesson, exercises, a plan…) added from the Progress tab, kept in data/pages/
(never published) and opened inside the app at /pages/<name>.

A page keeps its progress (ticks, answers, reviews…) on the server, so it is the same on the phone and the PC:

    GET  /api/pages/<name>/state            → {"state": {...} or null}
    POST /api/pages/<name>/state  {state}   → saves it (data/pages/<name>.state.json)

A page reads its name from its own address (location.pathname). Standard library only.

Training on the page's topics: <meta name="coach:topics" content="made-madeni,give-receive"> (topic ids from
coach/curriculum.py) adds a « Practise » button to the page in the Progress tab; a link to /?practice=<ids> from
inside the page starts a free practice on those topics.
"""

import json
import re
from pathlib import Path

DIR = Path("data") / "pages"
MAX_SIZE = 2_000_000   # 2 MB: a sheet is text


def slug(filename: str) -> str:
    """« Planning japonais (v2).html » → « planning-japonais-v2 »."""
    stem = re.sub(r"\.html?$", "", Path(filename or "").name, flags=re.I)
    stem = re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")
    return stem[:60] or "page"


def valid(name: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,59}", name or ""))


def path_of(name: str) -> Path:
    return DIR / f"{name}.html"


def title_of(html: str, default: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, flags=re.I | re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m and m.group(1).strip() else default


def topics_of(html: str) -> list:
    m = re.search(r'<meta\s+name=["\']coach:topics["\']\s+content=["\']([^"\']*)["\']', html, flags=re.I)
    return [t for t in re.split(r"[,|\s]+", m.group(1)) if re.fullmatch(r"[a-z0-9-]+", t)] if m else []


def list_pages() -> list:
    if not DIR.exists():
        return []
    pages = []
    for p in sorted(DIR.glob("*.html"), key=lambda p: p.stat().st_mtime, reverse=True):
        head = p.read_text(encoding="utf-8", errors="replace")[:4000]
        pages.append({"name": p.stem, "title": title_of(head, p.stem), "topics": topics_of(head)})
    return pages


def add(filename: str, html: str) -> dict:
    """Adds (or replaces, same name) a page. Its saved progress is kept."""
    if not html or len(html.encode("utf-8")) > MAX_SIZE:
        raise ValueError("empty or too large (2 MB max)")
    if "<html" not in html[:2000].lower() and "<!doctype" not in html[:200].lower():
        raise ValueError("not an HTML page")
    name = slug(filename)
    DIR.mkdir(parents=True, exist_ok=True)
    path_of(name).write_text(html, encoding="utf-8")
    return {"name": name, "title": title_of(html, name)}


def delete(name: str) -> None:
    for p in (path_of(name), DIR / f"{name}.state.json"):
        if p.exists():
            p.unlink()


def load_state(name: str):
    try:
        return json.loads((DIR / f"{name}.state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save_state(name: str, state) -> None:
    if not path_of(name).exists():
        raise FileNotFoundError(name)
    body = json.dumps(state, ensure_ascii=False)
    if len(body) > MAX_SIZE:
        raise ValueError("state too large")
    tmp = DIR / f"{name}.state.json.tmp"
    tmp.write_text(body, encoding="utf-8")
    tmp.replace(DIR / f"{name}.state.json")
