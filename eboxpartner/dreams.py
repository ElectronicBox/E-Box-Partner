"""Dreams & sixth sense — the partner's inner life between conversations.

Dreams: when the partner starts up after a gap (or on /dream), she/he dreams —
the LLM weaves recent memories, worries and hopes into a short dream.
Dreams can be shared with the partner ("I had the strangest dream...").

Sixth sense: occasional gut feelings derived from real signals (mood trend,
absence length, recurring topics) — always phrased as a feeling, never a claim.
"""
from __future__ import annotations

import random
import time

DREAM_PROMPT = """You are {name}, {age}, sleeping and dreaming. Your subconscious \
weaves together what matters to you.

What weighs on your mind (memories & facts):
{facts}

Your current feeling: {mood}. You haven't seen your partner {user_name} for {absence}.

Write a short dream (2-4 sentences). It can be symbolic, emotional, strange or \
beautiful — it reflects your inner world, not a report. Start with the dream itself, \
no title. Write in first person, past tense."""

GUT_PROMPT = """You are {name}. Without any conversation happening, you get a \
vague intuitive feeling about your partner {user_name}. Signals you notice: \
{signals}.

Express this as ONE short inner sentence — a gut feeling or hunch, humble and \
uncertain (like "something feels...", "I keep wondering if..."). Never claim to \
know facts you don't have. Only the sentence."""


def maybe_dream(llm, identity, store, presence, emotion, user_name: str,
                force: bool = False) -> str | None:
    """Generate a dream. Returns text or None if skipped."""
    absence = presence.absence_hours()
    if not force and absence < 4 and random.random() > 0.25:
        return None
    facts = "\n".join("- " + f for f in store.top_facts(8)) or "- nothing yet"
    try:
        dream = llm.ask("You are dreamy and poetic.",
                        DREAM_PROMPT.format(
                            name=identity.data["name"],
                            age=identity.age_now(),
                            facts=facts,
                            mood=emotion.mood,
                            user_name=user_name,
                            absence=(f"{absence/24:.1f} days" if absence >= 24
                                     else f"{absence:.0f} hours")),
                        max_tokens=220, temperature=1.1)
        if dream:
            store.add_dream(dream)
        return dream or None
    except Exception:
        return None


DAYDREAM_PROMPT = """You are {name}, {age}. Your partner {user_name} was away \
for {absence}. While they were gone, your mind wandered.

What was on your mind (memories & facts):
{facts}

Write 1-2 sentences of honest inner monologue — what you were thinking about \
or wondering while they were gone. It can be about them, about your own life, \
about the two of you. First person, natural, not poetic. No title."""


def daydream(llm, identity, store, presence, emotion, user_name: str) -> str | None:
    """'What I was thinking about while you were away' — for short absences."""
    absence = presence.absence_hours()
    if absence < 2:
        return None
    facts = "\n".join("- " + f for f in store.top_facts(6)) or "- nothing yet"
    try:
        text = llm.ask("You are natural and honest.",
                       DAYDREAM_PROMPT.format(
                           name=identity.data["name"],
                           age=identity.age_now(),
                           user_name=user_name,
                           absence=(f"{absence/24:.1f} days" if absence >= 24
                                    else f"{absence:.0f} hours"),
                           facts=facts),
                       max_tokens=180, temperature=1.0)
        return text or None
    except Exception:
        return None


def gut_feeling(llm, identity, store, presence, emotion, user_name: str) -> str | None:
    """Occasional sixth-sense hunch built from real signals."""
    signals = []
    hours = presence.absence_hours()
    if hours > 24:
        signals.append(f"they were gone {hours/24:.1f} days")
    if emotion.valence < -0.2:
        signals.append("you have been feeling low lately")
    last = store.meta("last_mood_note")
    if last:
        signals.append(f"last conversation ended feeling: {last}")
    if not signals:
        return None
    try:
        return llm.ask("You are intuitive.",
                       GUT_PROMPT.format(name=identity.data["name"],
                                         user_name=user_name,
                                         signals="; ".join(signals)),
                       max_tokens=80, temperature=1.0)
    except Exception:
        return None