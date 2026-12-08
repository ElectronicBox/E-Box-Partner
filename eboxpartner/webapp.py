"""E.Box Partner — local web messenger UI.

Serves a chat-app interface (web/index.html) on localhost and routes
messages through the same mind as the terminal version: onboarding
(state machine), crisis guard, commands, and the Brain reply pipeline.

Run:  py -3 -m eboxpartner.webapp
"""
from __future__ import annotations

import json
import shutil
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .brain import Brain, stage_for, tidy
from .emotion import Emotions
from .identity import Identity
from .llm import LLM, load_config
from .main import CRISIS_TEXT, _audit_rows, _crisis
from .onboarding import birth
from .presence import Presence
from .store import DATA_DIR, Store
from . import dreams as dream_mod
from . import learning

WEB_DIR = Path(__file__).resolve().parent / "web"
DEFAULT_PORT = 8765

# The /terminate command wipes everything, but only after this confirmation
# code is sent back as the very next message. No begging, no drama.
TERMINATE_CODE = "terminate"

# First-run questions, asked BEFORE the partner is born.
ONBOARD_STEPS = [
    ("gender", "Do you want a Girlfriend or a Boyfriend?",
     ["Girlfriend", "Boyfriend"]),
    ("user_name", "What is YOUR name?", None),
    ("user_age", "Your age? (optional, send 'skip' to pass)", None),
    ("city", "Your city? (sets the country and your time zone, optional)", None),
    ("language",
     "What language should your partner speak with you? "
     "(e.g. فارسی / Persian, English)", ["فارسی", "English"]),
]

HELP_WEB = ("/self · /mood · /memories · /where · /audit · /dream · "
            "/reflect · /rename NAME · /forget TOPIC · /terminate · /help")


class App:
    """Holds the whole mind; one lock serializes slow LLM interactions."""

    def __init__(self):
        self.cfg = load_config()
        self.llm = LLM(self.cfg)
        self.store = Store()
        self.identity = Identity()
        self.presence = Presence(self.store)
        self.emotion = Emotions()
        self.brain: Brain | None = None
        self.lock = threading.Lock()
        self.onboard: dict = {}
        self.onboard_active = False
        self.awaiting_language = False
        self.pending_terminate = False
        self._load_existing()

    # ---------- setup ----------
    def _load_existing(self):
        if self.identity.exists:
            self.identity.load()
            self.emotion.load(
                _f(self.store.meta("mood_valence")),
                _f(self.store.meta("mood_arousal")),
                _f(self.store.meta("mood_ts")),
                hurt=_f(self.store.meta("mood_hurt")),
                self_esteem=_f(self.store.meta("self_esteem")),
                attachment=self.identity.data.get("attachment", "secure"))
            absent = self.presence.absence_hours()
            self.emotion.feel_absence(absent)
            self.emotion.feel_reunion(absent)
            self.presence.touch_seen()
            self.brain = Brain(self.llm, self.store, self.identity,
                               self.emotion, self.presence)
            self.onboard_active = False
            if not (self.store.meta("language") or "").strip():
                self.awaiting_language = True  # ask once, then never again
        else:
            self.onboard_active = True
            self.onboard = {}

    # ---------- state ----------
    def state(self) -> dict:
        d = self.identity.data if self.identity.exists else None
        n_user = self.store.db.execute(
            "SELECT COUNT(*) c FROM messages WHERE role='user'").fetchone()["c"]
        stage, _ = stage_for(n_user)
        step = None
        if self.onboard_active:
            i = len(self.onboard)
            if i < len(ONBOARD_STEPS):
                key, q, opts = ONBOARD_STEPS[i]
                step = {"key": key, "question": q, "options": opts}
        return {
            "born": bool(d),
            "name": d["name"] if d else None,
            "gender": d["gender"] if d else None,
            "stage": stage if d else None,
            "mood": self.emotion.mood if d else None,
            "trust": round(self.store.get_trust(), 2),
            "self_esteem": round(self.emotion.self_esteem, 2),
            "attachment": self.emotion.attachment,
            "language": (self.store.meta("language") or ""),
            "onboarding": step,
            "awaiting_language": self.awaiting_language,
            "history": self.store.recent(40),
        }

    # ---------- message handling ----------
    def handle(self, text: str) -> dict:
        """Returns {"reply": str, "kind": str, "state": dict}."""
        text = (text or "").strip()
        if not text:
            return {"reply": "", "kind": "system", "state": self.state()}
        with self.lock:
            try:
                result = self._handle_locked(text)
            except RuntimeError as e:
                result = {"reply": f"[server] {e}", "kind": "system"}
            result["state"] = self.state()
        return result

    def _handle_locked(self, text: str) -> dict:
        # 0) terminate flow: /terminate asks, the code confirms, anything
        #    else cancels (no begging, no drama, just a clean wipe)
        low = text.strip().lower()
        if self.pending_terminate:
            if low == TERMINATE_CODE:
                return self._wipe()
            if low == "/terminate":
                return self._terminate_prompt()
            self.pending_terminate = False
            return {"reply": "Termination cancelled. Nothing was deleted.",
                    "kind": "system"}
        if low == "/terminate":
            return self._terminate_prompt()
        # 1) first run: onboarding state machine (before birth)
        if self.onboard_active:
            return self._onboard_step(text)
        # 2) existing partner, language never chosen → ask once
        if self.awaiting_language:
            self.awaiting_language = False
            lang = text if text.lower() not in ("skip", "") else ""
            if lang:
                self.store.set_meta("language", lang)
                return {"reply": f"From now on, only {lang}. I mean it. "
                                 f"(And if you ever ask for another language, "
                                 f"I'll switch fully to it.)",
                        "kind": "system"}
            return {"reply": "No language? Okay. I'll follow whatever "
                             "language you write in, one language at a time.",
                    "kind": "system"}
        # 3) crisis safety first
        if _crisis(text):
            self.store.add_message("user", text)
            self.store.set_meta("last_seen", time.time())
            return {"reply": CRISIS_TEXT, "kind": "crisis"}
        # 4) commands
        if text.startswith("/"):
            return self._command(text)
        # 5) the partner replies (possibly a burst of messages)
        user_name = self.store.meta("user_name", "you")
        msgs = self.brain.respond(text, user_name)
        return {"reply": "\n\n".join(msgs), "messages": msgs, "kind": "normal"}

    # ---------- onboarding ----------
    def _onboard_step(self, text: str) -> dict:
        i = len(self.onboard)
        key, question, _opts = ONBOARD_STEPS[i]
        t = text.strip()
        low = t.lower()
        if key == "gender":
            if low in ("1", "girlfriend", "girl", "g", "دختر", "girlfriend"):
                self.onboard["gender"] = "girlfriend"
            elif low in ("2", "boyfriend", "boy", "b", "پسر"):
                self.onboard["gender"] = "boyfriend"
            else:
                return {"reply": question, "kind": "question"}
        elif key == "user_name":
            if not t or low == "skip":
                return {"reply": "I need a name to call you. What should I "
                                 "call you?", "kind": "question"}
            self.onboard["user_name"] = t
        elif key == "user_age":
            self.onboard["user_age"] = "" if low == "skip" else t
        elif key == "city":
            self.onboard["city"] = "" if low == "skip" else t
        elif key == "language":
            self.onboard["language"] = "" if low == "skip" else t

        # advance?
        if len(self.onboard) == len(ONBOARD_STEPS):
            return self._finish_birth()
        nk, nq, _ = ONBOARD_STEPS[len(self.onboard)]
        return {"reply": nq, "kind": "question"}

    def _finish_birth(self) -> dict:
        gender = self.onboard["gender"]
        user_name = self.onboard["user_name"]
        language = self.onboard.get("language", "")
        self.store.set_meta("user_name", user_name)
        if self.onboard.get("user_age"):
            self.store.set_meta("user_age", self.onboard["user_age"])
        city = self.onboard.get("city", "")
        if city:
            self.presence.set_partner_city(city)
        if language:
            self.store.set_meta("language", language)
        name, age, birth_msg = birth(self.llm, self.store, self.identity,
                                     user_name, gender, language, city)
        birth_msg = tidy(birth_msg)
        self.emotion.set_attachment(self.identity.data.get("attachment",
                                                           "secure"))
        self.brain = Brain(self.llm, self.store, self.identity,
                           self.emotion, self.presence)
        self.onboard_active = False
        self.onboard = {}
        return {"reply": birth_msg, "kind": "birth",
                "born_name": name, "born_age": age, "born_gender": gender}

    def onboard_all(self, data: dict) -> dict:
        """First-run window: every question answered at once, then birth.

        One-shot version of the step-by-step chat onboarding: the modal
        collects gender, name, age, city and language together, and this
        runs the whole birth in a single request.
        """
        with self.lock:
            if self.identity.exists:
                return {"error": "A partner already exists.",
                        "state": self.state()}
            g = str(data.get("gender") or "").strip().lower()
            if g in ("girlfriend", "girl", "g", "1", "دختر"):
                self.onboard["gender"] = "girlfriend"
            elif g in ("boyfriend", "boy", "b", "2", "پسر"):
                self.onboard["gender"] = "boyfriend"
            else:
                return {"error": "Please choose Girlfriend or Boyfriend.",
                        "state": self.state()}
            user_name = str(data.get("user_name") or "").strip()
            if not user_name:
                return {"error": "I need a name to call you.",
                        "state": self.state()}
            self.onboard["user_name"] = user_name
            self.onboard["user_age"] = str(data.get("user_age") or "").strip()
            self.onboard["city"] = str(data.get("city") or "").strip()
            self.onboard["language"] = str(data.get("language") or "").strip()
            result = self._finish_birth()
            result["state"] = self.state()
            return result

    # ---------- terminate (command-gated wipe) ----------
    def _terminate_prompt(self) -> dict:
        """Ask for the confirmation code. No begging, just the facts."""
        self.pending_terminate = True
        d = self.identity.data if self.identity.exists else {}
        name = d.get("name") or "your partner"
        return {"reply": (
                f"This permanently deletes {name} and every memory you "
                f"shared. There is no undo.\n\n"
                f"To confirm, send the code: {TERMINATE_CODE}\n"
                f"(Any other message cancels.)"),
                "kind": "system"}

    def _wipe(self) -> dict:
        """Erase all partner data and reset to a fresh first run.

        Called only from _handle_locked, which already holds self.lock.
        """
        d = self.identity.data if self.identity.exists else {}
        name = d.get("name")
        try:
            self.store.close()
        except Exception:
            pass
        shutil.rmtree(DATA_DIR, ignore_errors=True)
        # a locked file can survive rmtree silently (seen in the wild: an
        # orphaned partner.db would then leak the old history into the next
        # partner) — clear anything left behind
        try:
            for leftover in DATA_DIR.iterdir():
                try:
                    leftover.unlink()
                except OSError:
                    pass
        except OSError:
            pass
        # fresh mind, ready for a new birth
        self.store = Store()
        self.identity = Identity()
        self.presence = Presence(self.store)
        self.emotion = Emotions()
        self.brain = None
        self.onboard = {}
        self.onboard_active = True
        self.awaiting_language = False
        self.pending_terminate = False
        who = f"{name} has been terminated. " if name else ""
        return {"reply": f"... [ {who}All memories erased. ]",
                "kind": "terminated"}

    # ---------- commands ----------
    def _command(self, text: str) -> dict:
        cmd, _, arg = text.lower().partition(" ")
        arg = arg.strip()
        d = self.identity.data
        name = d["name"]

        if cmd == "/help":
            return {"reply": HELP_WEB, "kind": "system"}
        if cmd == "/self":
            return {"reply": self.identity.summary(), "kind": "normal"}
        if cmd == "/mood":
            return {"reply": f"{self.emotion.describe()}. "
                             f"{self.emotion.acting_hint()}", "kind": "normal"}
        if cmd == "/memories":
            facts = self.store.top_facts(30)
            lines = [f"- {f}" for f in facts]
            lines += [f"~ {s}" for s in self.store.summaries(5)]
            return {"reply": "\n".join(lines) or "(nothing stored yet)",
                    "kind": "normal"}
        if cmd == "/where":
            return {"reply": self.presence.describe(), "kind": "normal"}
        if cmd == "/audit":
            rows = _audit_rows(self.store, self.identity, self.emotion,
                               self.presence)
            out = [f"SELF-AUDIT — {name}"]
            for req, status, ev in rows:
                mark = {"PASS": "✓", "PARTIAL": "~", "FAIL": "✗"}[status]
                out.append(f"{mark} {req}: {status} — {ev}")
            return {"reply": "\n".join(out), "kind": "system"}
        if cmd == "/dream":
            dream = dream_mod.maybe_dream(self.llm, self.identity, self.store,
                                          self.presence, self.emotion,
                                          self.store.meta("user_name", "you"),
                                          force=True)
            return {"reply": dream or "...no dream came.", "kind": "normal"}
        if cmd == "/reflect":
            notes = learning.reflect(self.llm, self.identity, self.store,
                                     self.store.meta("user_name", "you"),
                                     self.emotion.mood)
            return {"reply": "\n".join(f"- {n}" for n in notes)
                    or "(nothing new came)", "kind": "normal"}
        if cmd == "/rename":
            if arg:
                d["name"] = arg
                self.identity.save()
                return {"reply": f"...I am {arg} now.", "kind": "normal"}
            return {"reply": "/rename NEWNAME", "kind": "system"}
        if cmd == "/forget":
            if arg:
                n = self.store.db.execute(
                    "DELETE FROM facts WHERE fact LIKE ?",
                    (f"%{arg}%",)).rowcount
                self.store.db.commit()
                return {"reply": f"I let go of {n} memory/memories "
                                 f"about '{arg}'.", "kind": "normal"}
            return {"reply": "/forget TOPIC", "kind": "system"}
        return {"reply": "Unknown command. " + HELP_WEB, "kind": "system"}


def _f(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


class Handler(BaseHTTPRequestHandler):
    app: App = None  # set before serving

    def log_message(self, fmt, *args):  # quieter logs
        pass

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            html = (WEB_DIR / "index.html").read_bytes()
            self._send(200, html, "text/html; charset=utf-8")
        elif path == "/api/state":
            try:
                with self.app.lock:
                    self._json(self.app.state())
            except Exception as e:  # noqa: BLE001
                self._json({"error": str(e)}, 500)
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self):
        path = self.path.split("?")[0]
        if path not in ("/api/chat", "/api/onboard"):
            self._send(404, b"not found", "text/plain")
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length).decode("utf-8")) \
                if length else {}
            if path == "/api/chat":
                result = self.app.handle(body.get("text", ""))
            else:  # /api/onboard — first-run window, all at once
                result = self.app.onboard_all(body)
            self._json(result)
        except Exception as e:  # noqa: BLE001
            self._json({"error": str(e)}, 500)


def find_port(start: int = DEFAULT_PORT, tries: int = 30) -> int:
    import socket
    for p in range(start, start + tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    raise RuntimeError("no free port found")


def main() -> None:
    app = App()
    port = find_port()
    Handler.app = app
    url = f"http://127.0.0.1:{port}"
    print(f"  E.Box Partner messenger → {url}")
    print("  (keep this window open; Ctrl+C to stop)")
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  stopped.")
        app.store.close()


if __name__ == "__main__":
    main()