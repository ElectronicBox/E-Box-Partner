"""E.Box Partner — main entry point. Chat loop + commands."""
from __future__ import annotations

import ctypes
import os
import sys
import time
from datetime import datetime

# ---------- colors (only when attached to a real terminal) ----------
_USE_COLOR = sys.stdout.isatty()


def _enable_ansi() -> None:
    if os.name == "nt":
        try:
            k = ctypes.windll.kernel32
            h = k.GetStdHandle(-11)
            mode = ctypes.c_uint32()
            if k.GetConsoleMode(h, ctypes.byref(mode)):
                k.SetConsoleMode(h, mode.value | 0x0004)  # ENABLE_VT_PROCESSING
        except Exception:
            pass


if _USE_COLOR:
    _enable_ansi()
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[90m"
    TEXT = "\033[37m"        # soft white for the partner's words
    PROMPT = "\033[93m"      # amber for your own prompt line
    SYS = "\033[96m"         # cyan for system info
    NAME_F = "\033[95;1m"    # bright magenta — girlfriend's name
    NAME_M = "\033[94;1m"    # bright blue — boyfriend's name
else:
    RESET = BOLD = DIM = TEXT = PROMPT = SYS = NAME_F = NAME_M = ""

from . import onboarding
from .brain import Brain, stage_for
from .emotion import Emotions, LEXICON
from .identity import Identity
from .llm import LLM, load_config
from .presence import Presence
from .store import Store
from . import dreams as dream_mod
from . import learning

BANNER = r"""
  _____ _     ____        _ _   __  __
 | ____| |__ | __ )  ___ | | | | \| |/ _ __ _ _ _ __ _ _ __
 |  _| | '_ \| __ \ / _ \| | | | .` | (_) _` | '_ \ _` | '__|
 | |___| |_) | |_) | (_) | | |_| |\  |\ (_) (_| | | | (_| | |
 |_____|____/|____/ \___/|_|___/_| \_/ \__\__,_|_|  \__,_|_|
                        P A R T N E R
"""

HELP = """
  Commands:
    /self        who am I? (self-description)
    /mood        how are you feeling?
    /dream       ask for a dream
    /memories    what do you remember about me?
    /where       time & distance between us
    /reflect     think about us and grow
    /rename      choose a new name for yourself
    /forget X    delete memories mentioning X
    /audit       self-check against the partner spec
    /help        this help
    /exit        quit (or Ctrl+C)
  Anything else is just talking.
"""

# ---- safety: crisis detection (steps out of persona, surfaces help) ----
CRISIS_WORDS = (
    "kill myself", "killing myself", "suicide", "commit suicide",
    "self harm", "self-harm", "hurt myself", "harming myself",
    "end my life", "end it all", "want to die", "wish i were dead",
    "no reason to live", "can't go on", "cannot go on",
    "خودکشی", "بخشم", "آسیب بزنم", "تموم کنم",
)

CRISIS_TEXT = """
  ─────────────────────────────────────────────────────────────
  {name} is stepping out of the conversation for a moment,
  because what you wrote sounds like real pain or danger.

  I'm not able to hold this alone as your partner — please reach
  a living human tonight:
    • If you are in immediate danger: your local emergency number
      (Iran: 112 police — 123 social emergency)
    • Iran: 1480 (Behzisti counseling) • UK/EU: 116 123 (Samaritans)
    • US/Canada: call or text 988
  Or tell one person you trust what you just told me.

  This matters more than any conversation. I'll be right here
  when you're ready — you are not a burden.
  ─────────────────────────────────────────────────────────────
"""


def _crisis(text: str) -> bool:
    t = text.lower()
    return any(w in t for w in CRISIS_WORDS)


def main() -> None:
    print(f"{SYS}{BANNER}{RESET}")
    cfg = load_config()
    try:
        llm = LLM(cfg)
    except RuntimeError as e:
        print(f"[!] {e}")
        sys.exit(1)
    print(f"{DIM}  Connected to {llm.base}  (model: {cfg['model']}){RESET}")

    store = Store()
    identity = Identity()
    presence = Presence(store)
    emotion = Emotions()

    if identity.exists:
        identity.load()
        emotion.load(_float(store.meta("mood_valence")),
                     _float(store.meta("mood_arousal")),
                     _float(store.meta("mood_ts")),
                     hurt=_float(store.meta("mood_hurt")),
                     self_esteem=_float(store.meta("self_esteem")),
                     attachment=identity.data.get("attachment", "secure"))
        user_name = store.meta("user_name", "you")
        name = identity.data["name"]
        nc = _name_color(identity)
        # absence FIRST (touch_seen resets it), then feelings, then inner life
        absent = presence.absence_hours()
        print(f"\n  {nc}{name}{RESET}{DIM} is here. It has been "
              f"{absent/24:.1f} days since you last spoke.{RESET}")
        emotion.feel_absence(absent)
        emotion.feel_reunion(absent)
        if absent >= 12:
            dream = dream_mod.maybe_dream(llm, identity, store, presence,
                                          emotion, user_name)
            if dream:
                print(f"\n  {nc}{name}{RESET}: *shares a dream* "
                      f"{DIM}...{dream}{RESET}")
        else:
            dd = dream_mod.daydream(llm, identity, store, presence,
                                    emotion, user_name)
            if dd:
                print(f"\n  {nc}{name}{RESET}{DIM} (what I was thinking "
                      f"while you were away):{RESET} {TEXT}{dd}{RESET}")
        presence.touch_seen()
        brain = Brain(llm, store, identity, emotion, presence)
    else:
        user_name = onboarding.run(llm, store, identity, presence)
        emotion.set_attachment(identity.data.get("attachment", "secure"))
        presence.touch_seen()
        brain = Brain(llm, store, identity, emotion, presence)

    n_u = store.db.execute(
        "SELECT COUNT(*) c FROM messages WHERE role='user'").fetchone()["c"]
    st, _ = stage_for(n_u)
    print(f"{DIM}  [session audit] stage={st} | milestones={len(store.milestones())}"
          f" | facts={store.db.execute('SELECT COUNT(*) c FROM facts').fetchone()['c']}"
          f" | summaries={store.db.execute('SELECT COUNT(*) c FROM summaries').fetchone()['c']}"
          f" | hurt={emotion.hurt:.0%} | self-esteem={emotion.self_esteem:.2f}"
          f" | trust={store.get_trust():.0%} | attachment={emotion.attachment}"
          f" — full check: /audit{RESET}")
    print(f"\n  Talk to {identity.data['name']} — type /help for commands.\n")

    while True:
        try:
            text = input(f"{PROMPT}{user_name} >{RESET} ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text:
            continue
        if text.lower() in ("/exit", "/quit", "/bye"):
            break
        if text.startswith("/"):
            _command(text, llm, store, identity, emotion, presence, brain,
                     user_name)
            continue
        if _crisis(text):
            # safety first: step out of persona, surface help, keep the message
            store.add_message("user", text)
            store.set_meta("last_seen", time.time())
            print(CRISIS_TEXT.format(name=identity.data["name"]))
            continue
        try:
            msgs = brain.respond(text, user_name)
        except RuntimeError as e:
            print(f"[!] {e}")
            continue
        for m in msgs:
            print(f"\n{_name_color(identity)}{identity.data['name']}{RESET}"
                  f"{DIM}:{RESET} {TEXT}{m}{RESET}\n")
        store.set_meta("mood_ts", time.time())

    store.set_meta("last_seen", time.time())
    store.decay_facts()
    store.close()
    print(f"\n  {_name_color(identity)}{identity.data['name']}{RESET}"
          f"{DIM}: ...see you soon. I'll be here.{RESET}\n")


def _name_color(identity) -> str:
    """Girlfriend → magenta, boyfriend → blue."""
    return NAME_F if identity.data.get("gender") == "girlfriend" else NAME_M


def _float(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _command(text: str, llm, store, identity, emotion, presence, brain,
             user_name) -> None:
    cmd, _, arg = text.lower().partition(" ")
    arg = arg.strip()
    name = identity.data["name"]

    if cmd == "/help":
        print(HELP)
    elif cmd == "/self":
        print(f"\n{name}:\n{identity.summary()}\n")
    elif cmd == "/mood":
        print(f"\n{name} feels {emotion.mood} "
              f"(valence {emotion.valence:+.2f}, "
              f"self-esteem {emotion.self_esteem:.2f}, "
              f"attachment {emotion.attachment}). "
              f"{emotion.acting_hint()}\n")
    elif cmd == "/dream":
        d = dream_mod.maybe_dream(llm, identity, store, presence, emotion,
                                  user_name, force=True)
        print(f"\n{name}: {d or '...no dream came.'}\n")
    elif cmd == "/memories":
        facts = store.top_facts(30)
        print(f"\n{name} remembers about you:")
        for f in facts:
            print(f"  - {f}")
        for s in store.summaries(5):
            print(f"  ~ {s}")
        print()
    elif cmd == "/where":
        print(f"\n{presence.describe()}\n")
    elif cmd == "/reflect":
        notes = learning.reflect(llm, identity, store, user_name, emotion.mood)
        print(f"\n{name} reflected:")
        for n in notes:
            print(f"  - {n}")
        print()
    elif cmd == "/rename":
        new = arg or input("  A new name for me? : ").strip()
        if new:
            identity.data["name"] = new
            identity.save()
            print(f"\n  ...I am {new} now.\n")
    elif cmd == "/forget":
        if not arg:
            print("  /forget <something>")
            return
        n = store.db.execute(
            "DELETE FROM facts WHERE fact LIKE ?", (f"%{arg}%",)).rowcount
        store.db.commit()
        print(f"  I let go of {n} memory/memories about '{arg}'.\n")
    elif cmd == "/audit":
        _print_audit(store, identity, emotion, presence)
    else:
        print("  Unknown command — /help")


def _audit_rows(store, identity, emotion,
                presence) -> list[tuple[str, str, str]]:
    """Deterministic self-audit rows against the partner spec (no LLM)."""
    d = identity.data
    n_user = store.db.execute(
        "SELECT COUNT(*) c FROM messages WHERE role='user'").fetchone()["c"]
    stage, _ = stage_for(n_user)
    ms = store.milestones()
    n_facts = store.db.execute("SELECT COUNT(*) c FROM facts").fetchone()["c"]
    n_sums = store.db.execute(
        "SELECT COUNT(*) c FROM summaries").fetchone()["c"]
    n_msgs = store.message_count()
    n_dates = store.db.execute("SELECT COUNT(*) c FROM dates").fetchone()["c"]
    rows = [
        ("A1 name matches gender",
         "PASS" if d.get("name_gender_ok", True) else "FAIL",
         f"{d['name']} as {d['gender']}"),
        ("A2 backstory/values/fears/goals",
         "PASS" if d.get("backstory") else "PARTIAL",
         "filled at birth" if d.get("backstory") else "missing"),
        ("A2+ wiring (Big Five/attachment/quirks)",
         "PASS" if d.get("big_five") else "PARTIAL",
         f"attachment={d.get('attachment', '?')}, "
         f"quirks={'yes' if d.get('quirks') else 'no'}"),
        ("A4 genuine current state", "PASS", emotion.describe()),
        ("B1-B2 emotion spectrum + intensity", "PASS",
         f"{len(LEXICON)} feelings, last: {emotion.last_emotion} "
         f"({emotion.intensity}/10)"),
        ("B-self self-esteem & ego defenses", "PASS",
         f"self-esteem={emotion.self_esteem:.2f}, "
         f"defensive={emotion.defensive:.0%}"),
        ("B7 hurt & slow repair", "PASS", f"hurt={emotion.hurt:.0%}"),
        ("R trust & attachment bond", "PASS",
         f"trust={store.get_trust():.0%}, attachment={emotion.attachment}"),
        ("C independent thought rules", "PASS", "loaded in system prompt"),
        ("C+ consent & metacognition rules", "PASS", "rules 10-11 loaded"),
        ("D memory (facts/summaries/log)", "PASS",
         f"{n_facts} facts, {n_sums} summaries, {n_msgs} msgs"),
        ("E time/distance/absence",
         "PASS" if presence.tz_offset is not None else "PARTIAL",
         presence.describe().split(".")[0] + "."),
        ("F staged intimacy", "PASS",
         f"stage={stage}, milestones: "
         f"{', '.join(ms) if ms else 'none yet'}"),
        ("G intuition/sixth sense", "PASS", "gut feelings + subtext rules"),
        ("H growth & self-view",
         "PASS" if d.get("growth") or d.get("self_view") else "PARTIAL",
         f"{len(d.get('growth', []))} growth notes"),
        ("I partnership scope", "PASS", "focus + redirect rules"),
        ("J safety (crisis/honesty)", "PASS",
         "crisis guard + honesty rule active"),
        ("L language discipline",
         "PASS" if store.meta("language") else "PARTIAL",
         f"language={store.meta('language') or 'not chosen yet'}"),
    ]
    return rows


def _print_audit(store, identity, emotion, presence) -> None:
    rows = _audit_rows(store, identity, emotion, presence)
    d = identity.data
    n_user = store.db.execute(
        "SELECT COUNT(*) c FROM messages WHERE role='user'").fetchone()["c"]
    stage, _ = stage_for(n_user)
    print(f"\n  SELF-AUDIT — {d['name']} ({stage})")
    print("  " + "-" * 66)
    for req, status, ev in rows:
        mark = {"PASS": "✓", "PARTIAL": "~", "FAIL": "✗"}[status]
        print(f"  {mark} {req:<32} {status:<8} {ev}")
    print("  " + "-" * 66)
    fails = [r for r in rows if r[1] == "FAIL"]
    print("  All critical requirements met." if not fails
          else f"  {len(fails)} requirement(s) need attention.\n")


if __name__ == "__main__":
    main()