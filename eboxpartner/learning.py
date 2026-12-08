"""Learning — extracting lasting facts and self-improvement.

After conversations the partner:
  * extracts durable facts about the partner (name, likes, fears, events,
    promises, important dates) and stores them with importance scores,
  * periodically reflects on the relationship and writes growth notes,
    adjusting her/his own traits — this is the self-improvement loop.
"""
from __future__ import annotations

import json
import re

EXTRACT_PROMPT = """You extract MEMORY FACTS from a conversation turn between \
a partner-couple. Extract only durable, meaningful things about the HUMAN \
partner (the user): preferences, feelings, people, plans, worries, inside \
jokes, important dates, promises, habits. Skip small talk.

Reply with a JSON array only. Each item:
{{"fact": "<short third-person fact>", "importance": <0.0-1.0>,
"emotion": "<the feeling tied to it, or empty>",
"keywords": "<2-4 search keywords>", "type": "<fact|plan|date>",
"date": "<only if type is date: the calendar date, e.g. 'March 12' or '2026-03-12'>"}}.
Use type "plan" for future events/appointments/deadlines they mention.
Use type "date" for anniversaries, birthdays, or other recurring/meaningful
calendar dates (their own or a loved one's).
Max 4 items. If nothing is worth remembering, reply [].

Example: [{{"fact": "User's sister is getting married in March", \
"importance": 0.8, "emotion": "mixed joy and anxiety", "keywords": \
"sister wedding march", "type": "plan"}}]

Conversation:
User: {user}
Partner: {assistant}"""

REFLECT_PROMPT = """You are {name}, reflecting on your relationship with \
{user_name}. Recent things you remember about them:
{facts}

Your current mood: {mood}. Your traits: {traits}
Your current self-view: {self_view}

Write 1-2 short growth notes (lessons you learned — about them, or about \
yourself and how you relate). Then optionally suggest ONE trait adjustment \
(warmth/humor/bluntness/romance/curiosity/patience), and optionally ONE \
updated self-view sentence if you noticed a pattern in yourself \
(e.g. "I get defensive when...").

Also name ONE bias or blind spot you noticed in your own recent reasoning
(confirmation bias, halo effect, recency, self-serving — or "none").

Format:
NOTE: <note 1>
NOTE: <note 2>
ADJUST: <trait> <+/-0.1>   (or ADJUST: none)
SELF: <new self-view sentence>   (or SELF: none)
BIAS: <one sentence about your own bias>   (or BIAS: none)"""


def extract_facts(llm, store, user_text: str, assistant_text: str):
    """Pull durable facts from one exchange. Best-effort, never crashes the chat."""
    try:
        raw = llm.ask("You are a precise memory extractor.",
                      EXTRACT_PROMPT.format(user=user_text, assistant=assistant_text),
                      max_tokens=800, temperature=0.2)
        m = re.search(r"\[.*\]", raw, re.S)
        if not m:
            return 0
        items = json.loads(m.group(0))
        n = 0
        for it in items[:4]:
            fact = str(it.get("fact", "")).strip()
            if not fact or len(fact) < 8:
                continue
            try:
                imp = float(it.get("importance", 0.5))
            except (TypeError, ValueError):
                imp = 0.5
            emotion = str(it.get("emotion", "")).strip()
            keywords = str(it.get("keywords", "")).strip()
            # boost facts that look like dates/names/promises
            if re.search(r"\b(january|february|march|april|may|june|july|august|"
                         r"september|october|november|december|birthday|wedding|"
                         r"exam|job|mother|father|sister|brother|tomorrow|"
                         r"next week|friday|monday)\b", fact, re.I):
                imp = min(1.0, imp + 0.2)
            itype = str(it.get("type", "")).lower()
            if itype == "plan":
                store.add_plan(fact, when_text=keywords)
            elif itype == "date":
                date_txt = str(it.get("date", "")).strip()
                month, day = _parse_month_day(date_txt or fact)
                store.add_date(fact, when_text=date_txt or keywords,
                               month=month, day=day)
            store.add_fact(fact, imp, emotion=emotion, keywords=keywords)
            n += 1
        return n
    except Exception:
        return 0


MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"])}


def _parse_month_day(text: str) -> tuple[int | None, int | None]:
    """Extract (month, day) from text like 'March 12', '2026-03-12', '12/03'."""
    if not text:
        return None, None
    t = text.lower()
    iso = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)
    if iso:
        return int(iso.group(2)), int(iso.group(3))
    md = re.search(r"(\d{1,2})/(\d{1,2})", t)
    if md:
        return int(md.group(1)), int(md.group(2))
    for name, num in MONTHS.items():
        if name in t:
            d = re.search(r"\b(\d{1,2})\b", t.replace(name, ""))
            if d and 1 <= int(d.group(1)) <= 31:
                return num, int(d.group(1))
    return None, None


def reflect(llm, identity, store, user_name: str, mood: str):
    """Self-improvement loop: write growth notes, nudge traits."""
    facts = "\n".join("- " + f for f in store.top_facts(12)) or "- (nothing yet)"
    traits = ", ".join(f"{k} {v:.2f}" for k, v in identity.data["traits"].items())
    try:
        raw = llm.ask("You are introspective and honest.",
                      REFLECT_PROMPT.format(
                          name=identity.data["name"], user_name=user_name,
                          facts=facts, mood=mood, traits=traits,
                          self_view=identity.data.get("self_view")
                          or "(still discovering)"),
                      max_tokens=800, temperature=0.7)
        notes, adjust, self_view, bias = [], "none", "none", "none"
        for line in raw.splitlines():
            s = line.strip()
            if s.upper().startswith("NOTE:"):
                notes.append(s.split(":", 1)[1].strip())
            elif s.upper().startswith("ADJUST:"):
                adjust = s.split(":", 1)[1].strip()
            elif s.upper().startswith("SELF:"):
                self_view = s.split(":", 1)[1].strip()
            elif s.upper().startswith("BIAS:"):
                bias = s.split(":", 1)[1].strip()
        if bias and bias.lower() != "none":
            store.add_growth(f"Bias check: {bias}")
        for note in notes[:3]:
            if note:
                identity.add_growth(note)
                store.add_growth(note)
        if self_view and self_view.lower() != "none":
            identity.data["self_view"] = self_view
            identity.save()
            store.add_growth(f"I see myself differently now: {self_view}")
        if adjust and adjust.lower() != "none":
            parts = re.split(r"[\s+]+", adjust)
            if len(parts) >= 2:
                trait, val = parts[0].lower(), parts[1]
                try:
                    identity.nudge_trait(trait, float(val))
                    store.add_growth(f"I adjusted my {trait} to be "
                                     f"{'more' if float(val) > 0 else 'less'} "
                                     f"expressed. ({val})")
                except ValueError:
                    pass
        return notes
    except Exception:
        return []