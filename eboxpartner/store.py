"""Memory store — SQLite-backed long-term memory.

Design goal: remember everything meaningful without wasting space.
  * every message is kept (raw log),
  * important facts are extracted and kept permanently with importance scores,
  * old conversation chunks are compressed into short summaries by the LLM,
  * rarely-used low-importance facts decay (archived, not deleted),
  * FTS5 full-text search for recall (falls back to LIKE if unavailable).
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
DB_PATH = DATA_DIR / "partner.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL, role TEXT, content TEXT);
CREATE TABLE IF NOT EXISTS facts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL, fact TEXT, importance REAL DEFAULT 0.5,
    hits INTEGER DEFAULT 0, last_hit REAL,
    emotion TEXT DEFAULT '', keywords TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS summaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL, upto INTEGER, text TEXT);
CREATE TABLE IF NOT EXISTS emotions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL, valence REAL, arousal REAL, mood TEXT, note TEXT,
    intensity REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS dreams (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL, text TEXT, shared INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS growth (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL, note TEXT);
CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL, plan TEXT, when_text TEXT DEFAULT '', done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS dates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL, label TEXT, when_text TEXT DEFAULT '',
    month INTEGER, day INTEGER);
"""

# migrations for databases created before these columns existed
_MIGRATIONS = [
    "ALTER TABLE facts ADD COLUMN emotion TEXT DEFAULT ''",
    "ALTER TABLE facts ADD COLUMN keywords TEXT DEFAULT ''",
    "ALTER TABLE emotions ADD COLUMN intensity REAL DEFAULT 0",
]

MILESTONE_KEYS = ("first_laugh", "first_disagreement",
                  "first_vulnerability", "first_care")

_FTS = """
CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts
USING fts5(content, content=messages, content_rowid=id);
"""

_FTS_TRIGGERS = """
CREATE TRIGGER IF NOT EXISTS messages_ai AFTER INSERT ON messages begin
  INSERT INTO messages_fts(rowid, content) VALUES (new.id, new.content);
END;
"""


class Store:
    def __init__(self, db_path: Path = DB_PATH):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        # check_same_thread=False: the web server handles requests on worker
        # threads; App serializes all DB access with its lock.
        self.db = sqlite3.connect(str(db_path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(_SCHEMA)
        for mig in _MIGRATIONS:  # best-effort: fails if column exists
            try:
                self.db.execute(mig)
            except sqlite3.Error:
                pass
        self.fts_ok = True
        try:
            self.db.executescript(_FTS + _FTS_TRIGGERS)
        except sqlite3.Error:
            self.fts_ok = False
        self.db.commit()

    # ---- meta ----
    def meta(self, key: str, default=None):
        row = self.db.execute("SELECT v FROM meta WHERE k=?", (key,)).fetchone()
        return row["v"] if row else default

    def set_meta(self, key: str, value) -> None:
        self.db.execute(
            "INSERT INTO meta(k,v) VALUES(?,?) "
            "ON CONFLICT(k) DO UPDATE SET v=excluded.v",
            (key, str(value)))
        self.db.commit()

    # ---- messages ----
    def add_message(self, role: str, content: str) -> None:
        self.db.execute("INSERT INTO messages(ts,role,content) VALUES(?,?,?)",
                        (time.time(), role, content))
        self.db.commit()

    def recent(self, n: int = 20) -> list[dict]:
        rows = self.db.execute(
            "SELECT role,content FROM messages ORDER BY id DESC LIMIT ?", (n,)
        ).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    def message_count(self) -> int:
        return self.db.execute("SELECT COUNT(*) c FROM messages").fetchone()["c"]

    def recall(self, query: str, k: int = 5) -> list[str]:
        """Find past conversation lines related to `query`."""
        words = [w for w in query.lower().split() if len(w) > 3][:6]
        if not words:
            return []
        out: list[str] = []
        if self.fts_ok:
            match = " OR ".join(f'"{w}"' for w in words)
            try:
                rows = self.db.execute(
                    "SELECT m.content FROM messages_fts f "
                    "JOIN messages m ON m.id=f.rowid "
                    "WHERE messages_fts MATCH ? ORDER BY m.id DESC LIMIT ?",
                    (match, k)).fetchall()
                out = [r["content"] for r in rows]
            except sqlite3.Error:
                out = []
        if not out:
            for w in words:
                rows = self.db.execute(
                    "SELECT content FROM messages WHERE content LIKE ? "
                    "ORDER BY id DESC LIMIT ?", (f"%{w}%", k)).fetchall()
                out.extend(r["content"] for r in rows)
        # de-dup, keep order
        seen, uniq = set(), []
        for c in out:
            if c not in seen:
                seen.add(c)
                uniq.append(c)
        return uniq[:k]

    # ---- facts ----
    def add_fact(self, fact: str, importance: float = 0.5,
                 emotion: str = "", keywords: str = "") -> None:
        dup = self.db.execute(
            "SELECT id FROM facts WHERE fact=?", (fact,)).fetchone()
        if dup:
            self.db.execute(
                "UPDATE facts SET importance=MIN(1.0,importance+0.1),ts=? "
                "WHERE id=?", (time.time(), dup["id"]))
        else:
            self.db.execute(
                "INSERT INTO facts(ts,fact,importance,last_hit,emotion,keywords) "
                "VALUES(?,?,?,?,?,?)",
                (time.time(), fact, importance, time.time(), emotion, keywords))
        self.db.commit()

    # ---- relationship milestones ----
    def set_milestone(self, key: str) -> bool:
        """Record a milestone once. Returns True if newly reached."""
        if key not in MILESTONE_KEYS:
            return False
        if self.meta(f"ms_{key}"):
            return False
        self.set_meta(f"ms_{key}", time.time())
        return True

    def milestones(self) -> dict[str, float]:
        out = {}
        for k in MILESTONE_KEYS:
            v = self.meta(f"ms_{k}")
            if v:
                out[k] = float(v)
        return out

    # ---- plans & future dates ----
    def add_plan(self, plan: str, when_text: str = "") -> None:
        self.db.execute(
            "INSERT INTO plans(ts,plan,when_text) VALUES(?,?,?)",
            (time.time(), plan, when_text))
        self.db.commit()

    def upcoming_plans(self, limit: int = 5) -> list[dict]:
        rows = self.db.execute(
            "SELECT id,plan,when_text FROM plans WHERE done=0 "
            "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"id": r["id"], "plan": r["plan"], "when": r["when_text"]}
                for r in rows]

    def done_plan(self, plan_id: int) -> None:
        self.db.execute("UPDATE plans SET done=1 WHERE id=?", (plan_id,))
        self.db.commit()

    # ---- meaningful dates & anniversaries ----
    def add_date(self, label: str, when_text: str = "",
                 month: int | None = None, day: int | None = None) -> None:
        dup = self.db.execute(
            "SELECT id FROM dates WHERE label=?", (label,)).fetchone()
        if dup:
            return
        self.db.execute(
            "INSERT INTO dates(ts,label,when_text,month,day) VALUES(?,?,?,?,?)",
            (time.time(), label, when_text, month, day))
        self.db.commit()

    def upcoming_dates(self, within_days: int = 14) -> list[dict]:
        """Dates whose month/day falls within the next `within_days` days."""
        from datetime import datetime, timedelta
        out = []
        today = datetime.now().date()
        rows = self.db.execute(
            "SELECT label,when_text,month,day FROM dates").fetchall()
        for r in rows:
            if r["month"] and r["day"]:
                try:
                    next_occ = today.replace(month=r["month"], day=r["day"])
                    if next_occ < today:
                        next_occ = next_occ.replace(year=today.year + 1)
                    delta = (next_occ - today).days
                    if delta <= within_days:
                        out.append({"label": r["label"],
                                    "when": r["when_text"], "days": delta})
                except ValueError:
                    pass  # e.g. Feb 30
            elif r["when_text"]:
                out.append({"label": r["label"], "when": r["when_text"],
                            "days": None})
        return out

    # ---- trust score (accumulates with reliability) ----
    def get_trust(self) -> float:
        v = self.meta("trust")
        try:
            return float(v) if v is not None else 0.5
        except ValueError:
            return 0.5

    def add_trust(self, delta: float) -> float:
        t = max(0.0, min(1.0, self.get_trust() + delta))
        self.set_meta("trust", round(t, 3))
        return t

    def top_facts(self, n: int = 25) -> list[str]:
        rows = self.db.execute(
            "SELECT fact FROM facts WHERE importance>0.25 "
            "ORDER BY importance DESC, ts DESC LIMIT ?", (n,)).fetchall()
        return [r["fact"] for r in rows]

    def decay_facts(self) -> int:
        """Lower importance of facts untouched for 30+ days; archive the dead."""
        cutoff = time.time() - 30 * 86400
        cur = self.db.execute(
            "UPDATE facts SET importance=importance-0.05 "
            "WHERE last_hit<? AND importance>0.26", (cutoff,))
        self.db.execute(
            "UPDATE facts SET importance=0.1 WHERE importance<=0.26 "
            "AND last_hit<?", (cutoff,))
        self.db.commit()
        return cur.rowcount

    def touch_fact(self, fact_substr: str) -> None:
        self.db.execute(
            "UPDATE facts SET hits=hits+1,last_hit=? WHERE fact LIKE ?",
            (time.time(), f"%{fact_substr}%"))
        self.db.commit()

    # ---- summaries ----
    def add_summary(self, upto_id: int, text: str) -> None:
        self.db.execute("INSERT INTO summaries(ts,upto,text) VALUES(?,?,?)",
                        (time.time(), upto_id, text))
        self.db.commit()

    def summaries(self, limit: int = 6) -> list[str]:
        rows = self.db.execute(
            "SELECT text FROM summaries ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [r["text"] for r in reversed(rows)]

    def last_summarized_id(self) -> int:
        row = self.db.execute("SELECT MAX(upto) m FROM summaries").fetchone()
        return row["m"] or 0

    # ---- emotions / dreams / growth ----
    def log_emotion(self, valence: float, arousal: float, mood: str,
                    note: str = "", intensity: float = 0.0) -> None:
        self.db.execute(
            "INSERT INTO emotions(ts,valence,arousal,mood,note,intensity) "
            "VALUES(?,?,?,?,?,?)",
            (time.time(), valence, arousal, mood, note, intensity))
        self.db.commit()

    def add_dream(self, text: str) -> None:
        self.db.execute("INSERT INTO dreams(ts,text) VALUES(?,?)",
                        (time.time(), text))
        self.db.commit()

    def last_dream(self):
        row = self.db.execute(
            "SELECT text,ts FROM dreams ORDER BY id DESC LIMIT 1").fetchone()
        return (row["text"], row["ts"]) if row else None

    def add_growth(self, note: str) -> None:
        self.db.execute("INSERT INTO growth(ts,note) VALUES(?,?)",
                        (time.time(), note))
        self.db.commit()

    def growth_notes(self, limit: int = 10) -> list[str]:
        rows = self.db.execute(
            "SELECT note FROM growth ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [r["note"] for r in reversed(rows)]

    def close(self) -> None:
        self.db.close()