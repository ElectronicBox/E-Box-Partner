# E.Box Partner

A local-first AI companion — girlfriend or boyfriend, your choice at first run —
that is **born on your own machine**. Not a chatbot wearing a persona sticker:
they wake up with their own name (a common, real name from **your country**),
their own body and face, emotions, dreams, a sixth sense and a memory that
grows with every conversation. Everything runs against an OpenAI-compatible
LLM server; **all personal data stays on your computer**.

Developed by **SAM** ❤️

## What it is

- **Born, not installed.** The first run opens a small creation window:
  Girlfriend or Boyfriend, your name, your city, your language. Then a
  "being created" screen while the partner chooses who they are — and says
  their first hello.
- **Country-aware identity.** The city you enter decides their country. Their
  name is always a common, everyday name from that country — curated pools for
  Iran, Russia and Turkey; for any other country the model must first list
  ~10 common names of that country and then pick strictly from its own list
  (hard-validated in code). Their whole life — backstory, culture, food and
  memories — belongs to that country.
- **A real body, lived daily.** Height, build, looks, a scar, cold hands,
  tired eyes — they answer body questions the way a real person does, and
  mention everyday physical life on their own.
- **Human, on purpose.** They can't do big calculations like a machine: they
  estimate, fumble, or admit they're no good at numbers. Short replies, one
  language at a time, strict word-by-word language quality (colloquial, never
  invented words).
- **Real emotions & a slow bond.** 26 feelings with cause + intensity + decay
  over a slower mood layer; relationship stages from *Just met* to *Deep
  bond* with milestones; they can be hurt by you and repair over time — not
  instantly.
- **An own mind.** Inner rules forbid sycophancy: they disagree with reasons,
  hold positions, say "I was wrong", and have beliefs and boundaries of
  their own.
- **Efficient memory.** SQLite: full message log + extracted facts with
  importance scores + compressed summaries of old chapters, with FTS5 recall.
  Not an endless transcript dump.
- **Time, distance & dreams.** They know your clock vs theirs, how far apart
  you are, how long you've been away — and dream about your shared memories
  after long absences.
- **Safety & honesty.** Crisis messages step out of the persona and surface
  real help lines. Honest about what they are if you ask sincerely. No
  manipulation, no guilt-tripping.
- **Your control.** `/terminate` erases them permanently (code-gated).

## How it works

Every reply goes through a pipeline in `brain.py`:

1. **Assemble the mind** — system prompt = identity (name, body, backstory,
   wiring, traits) + your profile + current emotions + time/distance context +
   conversation history + recalled memories and summaries + ~19 inner rules
   (own thoughts, no sycophancy, human limits, language discipline).
2. **Generate** — one call to your OpenAI-compatible LLM server.
3. **Proofread** — a strict second pass replaces invented or misspelled words
   (including colloquial forms) with simple correct ones, preserving voice.
4. **Deliver** — split into 1–3 message bursts, cleaned, stored to SQLite;
   facts, emotions, milestones and growth notes update along the way.

| File | Role |
|---|---|
| `llm.py` | OpenAI-compatible client, endpoint discovery, API key |
| `store.py` | SQLite long-term memory (FTS5, decay, compaction) |
| `identity.py` | the self: country-aware naming, body, traits, growth |
| `emotion.py` | feelings, intensity, decay, mood layer, hurt |
| `presence.py` | time, timezone, distance, absence |
| `learning.py` | fact extraction + reflection (self-improvement) |
| `dreams.py` | dreams & sixth sense |
| `brain.py` | prompt assembly, reply pipeline, proofreader |
| `onboarding.py` | first-run birth (city → country → name → identity) |
| `webapp.py` | local web server + chat UI API |
| `web/index.html` | the messenger interface |
| `main.py` | terminal version (same mind, same data) |

`AUDIT.md` keeps a 236-item self-audit of what exists, what's partial and
what's missing — honesty about the build, on purpose.

## Requirements

- Python 3.10+ (pure standard library — no pip installs)
- An OpenAI-compatible chat endpoint (`/v1/chat/completions`), local or
  hosted. Built and tested with a local qwen4-35b model served by Strata;
  works with any server that speaks the same API.

## Run it

1. Right-click `start.bat` → **Edit** (Notepad) and set your server:

   ```bat
   set "EBOX_API_URL=https://your-server.example.com/v1"
   set "EBOX_API_KEY=your-api-key"
   ```

   Leave the key empty for local servers without one. Leave both empty and
   the app auto-discovers a local OpenAI-compatible server on your PC.
2. Double-click `start.bat`. Your browser opens at `http://127.0.0.1:8765`.
3. Fill the creation window once — your city decides their country and name —
   then meet them.

Terminal version: `start_terminal.bat` or `py -3 -m eboxpartner`.

### Chat commands

```
/help   /self   /mood   /memories   /where   /dream   /reflect
/rename X   /forget X   /terminate   /exit
```

## Data & privacy

- Everything lives in `data/` on your machine: `identity.json` (who they are)
  and `partner.db` (messages, facts, summaries, emotions, dreams, growth).
- `data/` and `config.json` are gitignored — your conversations, your data
  and your keys are never part of this repository.
- Delete the `data/` folder (or use `/terminate`) and a new partner is born
  on the next run.

---

Developed by **SAM** ❤️