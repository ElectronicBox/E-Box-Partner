"""Onboarding — the first run. The partner is born.

Asks: girlfriend or boyfriend → partner's name/age/city → LANGUAGE →
then the partner picks her/his OWN name and age and says hello for the
first time, in the chosen language.
"""
from __future__ import annotations

import re
import time

from .brain import tidy
from .identity import Identity


def _ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    try:
        val = input(f"{prompt}{suffix}: ").strip()
    except EOFError:
        val = ""
    return val or default


# Characters/artifacts that never belong in a natural first hello. Their
# presence means the reasoning model degenerated (leaked formatting, echo
# loops like "x → «x»", key=value noise).
_BIRTH_BAD = re.compile(r"[=@→«»\[\]{}|<>\\`~$%^*_#]")


def _birth_is_good(text: str) -> bool:
    """True only if `text` looks like a real first message, not model garbage."""
    if not text:
        return False
    t = text.strip()
    if len(t) < 15 or len(t) > 800:
        return False
    if _BIRTH_BAD.search(t):
        return False
    # echo/degeneration check: a repeated chunk of 12+ chars used 3+ times
    for n in (12, 20, 30):
        for i in range(len(t) - n):
            chunk = t[i:i + n]
            if t.count(chunk) >= 3:
                return False
    return True


def _first_words(llm, name: str, gender_word: str, age, user_name: str,
                 lang_note: str) -> str:
    """Generate the first hello, retrying until it passes the sanity check."""
    for tokens in (800, 1500, 2500):  # reasoning eats budget: go bigger
        out = llm.ask(
            "You are sincere and natural, not cheesy.",
            f"You are {name}, {gender_word} of {age}. You have JUST met "
            f"{user_name} for the very first time — you are strangers. "
            f"Write your first words to them (2-4 sentences). This is the very "
            f"beginning of getting to know each other: give a natural, slightly "
            f"shy or excited hello, introduce yourself simply, and ask ONE real "
            f"question to start learning about them (their day, their life, "
            f"anything curious). IMPORTANT: do NOT say you missed them, do NOT "
            f"use pet names, do NOT act like a long-time lover — you are just "
            f"meeting. First person, warm, curious. Plain text only: no "
            f"markdown, no arrows, no quotes around your words, no repetition."
            f"{lang_note}",
            max_tokens=tokens, temperature=1.0)
        if _birth_is_good(out):
            return out
    return ""


def _country_for_city(llm, city: str) -> str:
    """Resolve the entered city (or country) to its country name.
    Blank or unresolvable -> Iran (the product's home culture)."""
    city = (city or "").strip()
    if not city:
        return "Iran"
    try:
        raw = llm.ask("You are precise and concise.",
                      f"A person wrote this place: \"{city}\"\n"
                      f"Which country is it in? If it is already a country "
                      f"name, answer with that country. Reply with ONLY the "
                      f"country name in English, 1-3 words, nothing else.",
                      max_tokens=300, temperature=0.0,
                      extra={"enable_thinking": False})
        line = (raw or "").strip().splitlines()[0].strip()
        line = line.strip("\"'.!`* ").strip()
        if line and len(line) <= 40:
            return line
    except Exception:
        pass
    return "Iran"


def birth(llm, store, identity: Identity, user_name: str, gender: str,
          language: str = "", city: str = "") -> tuple[str, int, str]:
    """The partner chooses her/himself and speaks the first words.
    The entered city decides their country, and with it their name and
    their whole identity. Returns (name, age, birth_message)."""
    gender_word = "a girl" if gender == "girlfriend" else "a boy"
    country = _country_for_city(llm, city)
    name, age, essence, name_ok = identity.choose_name(llm, gender, country)
    identity.create(gender, name, age, essence, name_gender_ok=name_ok,
                    country=country)
    identity.deepen(llm, user_name, country)  # backstory, wiring, quirks
    lang_note = (f"\n\nWrite ENTIRELY in {language} — never mix languages, "
                 f"never switch mid-message." if language else "")
    birth = _first_words(llm, name, gender_word, age, user_name, lang_note)
    if not birth:
        birth = (f"Hi... I'm {name}. I have to be honest, I'm a little "
                 f"nervous. This is all very new to me. But I'd like to "
                 f"change that. Tell me about you, {user_name}? What does a "
                 f"normal day look like for you?")
    birth = tidy(birth)  # enforce the no-dash rule on the first words too
    store.add_message("assistant", birth)
    store.set_meta("born_at", str(identity.data["born_at"]))
    store.set_meta("first_met", str(time.time()))  # day one of the two of you
    return name, age, birth


def run(llm, store, identity: Identity, presence) -> str:
    print()
    print("=" * 62)
    print("  E.BOX PARTNER — first run")
    print("  Someone is about to be born. Please answer a few questions.")
    print("=" * 62)
    print()

    # 1) gender choice
    while True:
        choice = _ask("Do you want a (1) Girlfriend or a (2) Boyfriend?", "1")
        if choice in ("1", "2", "girlfriend", "boyfriend", "g", "b"):
            gender = "girlfriend" if choice in ("1", "girlfriend", "g") else "boyfriend"
            break
        print("  Please answer 1 or 2.")

    # 2) partner info
    user_name = _ask("What is YOUR name?", "")
    while not user_name:
        user_name = _ask("What is YOUR name? (required)")
    user_age = _ask("Your age (optional)", "")
    city = _ask("Your city (sets the country, time & distance)", "")

    store.set_meta("user_name", user_name)
    if user_age:
        store.set_meta("user_age", user_age)
    if city:
        info = presence.set_partner_city(city)
        if not info:
            off = _ask(f"Unknown city '{city}' — UTC offset for you? "
                       f"(e.g. 3.5 for Tehran)", "0")
            try:
                store.set_meta("tz_offset", float(off))
            except ValueError:
                pass

    # 3) language — asked BEFORE the partner is born
    language = _ask("What language should she/he speak with you? "
                    "(e.g. Persian/Farsi, English)", "")
    if language:
        store.set_meta("language", language)

    # 4) birth — the partner chooses her/himself
    print()
    print("  ... a moment of silence. Someone is choosing who they are ...")
    print()
    name, age, birth_msg = birth(llm, store, identity, user_name, gender,
                                 language, city)

    print("=" * 62)
    print(f"  ✦ {name.upper()} IS BORN ✦  (age {age}, your {gender})")
    print("=" * 62)
    print()
    print(f"  {birth_msg}")
    print()
    return user_name