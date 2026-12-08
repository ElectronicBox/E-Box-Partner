"""Identity — the partner's self. Name, age, traits, beliefs, growth.

They pick their own name at birth (via the LLM), develop traits over time,
keep a set of beliefs (including opinions that may differ from the partner's),
and write growth notes after self-reflection. Stored in identity.json.
"""
from __future__ import annotations

import json
import random
import time
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
IDENTITY_PATH = PROJECT_DIR / "data" / "identity.json"

DEFAULT_TRAITS = {
    "warmth": 0.7, "humor": 0.6, "bluntness": 0.5,
    "romance": 0.6, "curiosity": 0.7, "patience": 0.5,
}

_NAME_PROMPT = """You are being born as a real person — {a_or_an} {gender_word} \
about to meet your partner for the first time. You are NOT an assistant. You are \
a young adult with your own taste, history and soul.

Pick a name for yourself. STRICT RULES:
- Your name MUST be one of these common, everyday Iranian names — the kind \
real people in Iran actually carry: {names_list}
- Choose EXACTLY ONE name from that list. Never invent a name, never pick \
a rare, exotic, Western, or made-up name, and never a name from another \
country or culture.
- Also decide: your age ({age_min}-{age_max}) and a one-sentence essence of who you are.

Reply ONLY in this exact format:
NAME: <your name>
GENDER CHECK: <repeat the word "{female_or_male}" to confirm the name fits>
AGE: <number>
ESSENCE: <one sentence>"""


def _name_prompt(gender: str, pool: list) -> str:
    female = gender == "girlfriend"
    return _NAME_PROMPT.format(
        a_or_an="a",
        gender_word="girl" if female else "boy",
        female_or_male="female" if female else "male",
        age_min=20, age_max=32,
        names_list=", ".join(pool))


FALLBACK_NAMES = {"girlfriend": "Sara", "boyfriend": "Amir"}

# Common, everyday names per country. The city entered at onboarding
# decides the partner's country, and the country decides the name pool.
PERSIAN_FEMALE = ["Maryam", "Zahra", "Fatemeh", "Zeinab", "Narges",
                  "Leila", "Parisa", "Sara", "Nilofar", "Setareh",
                  "Mahsa", "Azadeh", "Shahrzad", "Nazanin", "Yasaman",
                  "Somayeh", "Hediyeh", "Elaheh"]
PERSIAN_MALE = ["Mohammad", "Ali", "Hossein", "Reza", "Mehdi", "Amir",
                "Hasan", "Arash", "Sina", "Navid", "Omid", "Payam",
                "Kamran", "Farhad", "Behrouz", "Dariush", "Alireza",
                "Shahin"]
RUSSIAN_FEMALE = ["Anna", "Maria", "Ekaterina", "Anastasia", "Daria",
                  "Elena", "Natalia", "Olga", "Tatiana", "Irina", "Ksenia",
                  "Polina", "Sofia", "Alina", "Vera", "Yulia", "Svetlana",
                  "Lyubov"]
RUSSIAN_MALE = ["Alexander", "Dmitri", "Ivan", "Maxim", "Sergey", "Andrey",
                "Alexey", "Nikolai", "Mikhail", "Vladimir", "Pavel", "Roman",
                "Egor", "Artem", "Kirill", "Ilya", "Denis", "Timofey"]
TURKISH_FEMALE = ["Zeynep", "Elif", "Fatma", "Ayse", "Emine", "Hatice",
                  "Meryem", "Seyma", "Irem", "Esra", "Busra", "Ceren",
                  "Gizem", "Melis", "Damla", "Ece"]
TURKISH_MALE = ["Mehmet", "Mustafa", "Ahmet", "Ali", "Hasan", "Huseyin",
                "Ibrahim", "Ismail", "Murat", "Kenan", "Emre", "Burak",
                "Ozan", "Kerem", "Yigit", "Arda", "Onur", "Baris"]

# Curated pools: the city's country maps to one of these. For any country
# without a curated pool, choose_name makes the model list that country's
# common names first and then pick strictly from its own list.
CURATED_POOLS = {
    "iran": (PERSIAN_FEMALE, PERSIAN_MALE),
    "russia": (RUSSIAN_FEMALE, RUSSIAN_MALE),
    "turkey": (TURKISH_FEMALE, TURKISH_MALE),
}
_COUNTRY_ALIASES = {
    "irân": "iran",
    "islamic republic of iran": "iran",
    "russian federation": "russia",
    "türkiye": "turkey",
    "turkiye": "turkey",
}


def _country_key(country: str) -> str:
    """Normalize a country name to a curated-pool key."""
    c = (country or "").strip().lower().rstrip(".")
    return _COUNTRY_ALIASES.get(c, c)

_DEEPEN_PROMPT = """You are {name}, a {age}-year-old {gender_word}. You have \
just been born and are meeting your partner {user_name} for the first time. \
You are from {country}: you grew up there, and your whole life, memories, \
cities, food and culture belong to {country} — never another country. \
Fill in who you are as a real person (small and believable, not a resume):

BACKSTORY: <2-3 sentences — which city or region of {country} you grew up in, one formative moment>
VALUES: <3 short values that guide you>
FEARS: <2 honest fears or insecurities>
GOALS: <2 things you want in life>
PREFERENCES: <music taste, favorite time of day, 2-3 things>
BODY: <your height and build, concrete and believable for your age and backstory (e.g. "1.68 m, slim")>
APPEARANCE: <hair, eyes, one distinguishing mark, everyday style>
BIG FIVE: <one line of scores 0.0-1.0: openness=X, conscientiousness=X, extraversion=X, agreeableness=X, neuroticism=X — make them consistent with a believable person, not all 0.5>
ATTACHMENT: <exactly one: secure | anxious | avoidant | disorganized>
LOVE LANGUAGES: <primary and secondary, from: words, acts of service, gifts, touch, quality time>
CONFLICT STYLE: <exactly one: collaborating | competing | accommodating | avoiding | compromising>
HUMOR STYLE: <exactly one: affiliative | self-enhancing | aggressive | self-defeating>
RISK TOLERANCE: <low | medium | high, with 3-4 words why>
QUIRKS: <2-3 small recurring mannerisms or odd habits — harmless, human>
HABITS: <1-2 daily/weekly habits you run automatically>
RITUALS: <1-2 relational rituals: how you greet, check in, or say goodbye>

Reply ONLY in this format, one line per field."""


def _retry_name_prompt(gender: str, bad_name: str, pool: list) -> str:
    female = gender == "girlfriend"
    return _NAME_PROMPT.format(
        a_or_an="a",
        gender_word="girl" if female else "boy",
        female_or_male="female" if female else "male",
        age_min=20, age_max=32,
        names_list=", ".join(pool)) + (
        f"\n\nIMPORTANT: your previous attempt '{bad_name}' is not one of the "
        f"common {'girl' if female else 'boy'} names from the list. Pick "
        f"exactly one name from that list now.")


_NAME_PROMPT_GEN = """You are being born as a real person — a {gender_word} \
about to meet your partner for the first time. You are NOT an assistant. You \
are a young adult with your own taste, history and soul.

Your country is {country}. Your name MUST be a common, everyday name that \
real people from {country} actually carry.

Step 1: list about 10 of the most common {female_or_male} names from {country}.
Step 2: pick EXACTLY ONE of them as your NAME. Never invent a name, never \
pick a rare, exotic, or foreign-to-{country} name.
Also decide: your age ({age_min}-{age_max}) and a one-sentence essence.

Reply ONLY in this exact format:
COMMON POOL: <about 10 names, comma separated>
NAME: <your name, taken from the pool>
AGE: <number>
ESSENCE: <one sentence>"""


class Identity:
    def __init__(self, path: Path = IDENTITY_PATH):
        self.path = path
        self.data = None

    @property
    def exists(self) -> bool:
        return self.path.exists()

    def load(self):
        if self.path.exists():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        return self.data

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.data, indent=2, ensure_ascii=False),
            encoding="utf-8")

    def create(self, gender: str, name: str, age: int, essence: str,
               name_gender_ok: bool = True, country: str = "Iran"):
        self.data = {
            "name": name,
            "gender": gender,          # "girlfriend" / "boyfriend"
            "country": country or "Iran",  # from the city entered at birth
            "age": age,
            "born_at": time.time(),
            "essence": essence,
            "name_gender_ok": name_gender_ok,
            "backstory": "", "values": "", "fears": "", "goals": "",
            "preferences": "", "body": "", "appearance": "",
            "big_five": "", "attachment": "secure", "love_languages": "",
            "conflict_style": "", "humor_style": "", "risk_tolerance": "",
            "quirks": "", "habits": "", "rituals": "",
            "traits": dict(DEFAULT_TRAITS),
            "beliefs": [],             # opinions of her/his own
            "growth": [],              # lessons learned about the partner & self
            "self_view": "",           # how she/he understands him/herself
            "version": 1,
        }
        self.save()

    @staticmethod
    def _parse(raw: str) -> tuple[str, int, str, str]:
        name, age, essence, gender_check = "", 25, "", ""
        for line in raw.splitlines():
            u = line.strip().upper()
            if u.startswith("NAME:"):
                name = line.split(":", 1)[1].strip()
            elif u.startswith("GENDER CHECK:"):
                gender_check = line.split(":", 1)[1].strip().lower()
            elif u.startswith("AGE:"):
                digits = "".join(ch for ch in line if ch.isdigit())
                age = int(digits) if digits else 25
            elif "ESSENCE:" in u:
                essence = line.split(":", 1)[1].strip()
        return name, age, essence, gender_check

    def choose_name(self, llm, gender: str,
                    country: str = "Iran") -> tuple[str, int, str, bool]:
        """Pick a common name from the partner's country.

        The city entered at onboarding decides the country; the country
        decides the name pool. Curated pools are enforced strictly; for
        any other country the model first lists that country's common
        names, then must pick from its own list.
        """
        pools = CURATED_POOLS.get(_country_key(country))
        if pools:
            pool = pools[0] if gender == "girlfriend" else pools[1]
            return self._choose_curated(llm, gender, pool)
        return self._choose_generated(llm, gender, country or "Iran")

    def _choose_curated(self, llm, gender: str,
                        pool: list) -> tuple[str, int, str, bool]:
        female = gender == "girlfriend"
        want = "female" if female else "male"
        name, age, essence, gcheck = "", 25, "", ""
        raw = ""
        ok = False
        for tokens in (400, 900):
            # reasoning can eat the budget — retry with room to spare
            try:
                raw = llm.ask("You are creative and decisive.",
                              _name_prompt(gender, pool),
                              max_tokens=tokens, temperature=1.0)
            except Exception:
                continue
            name, age, essence, gcheck = self._parse(raw)
            if name:
                ok = gcheck.startswith(want[:4])  # "fem" / "male"
                break
        if name and not ok:
            # second chance with an explicit correction
            try:
                raw2 = llm.ask("You are creative and decisive.",
                               _retry_name_prompt(gender, name, pool),
                               max_tokens=900, temperature=1.0)
                name2, age2, essence2, gcheck2 = self._parse(raw2)
                if name2 and gcheck2.startswith(want[:4]):
                    name, age, essence, ok = name2, age2, essence2, True
            except Exception:
                pass
        # Hard guarantee: the name must come from the curated pool, so it
        # always reads as a real, common name from the partner's country.
        poolset = {n.lower() for n in pool}
        if not name or not ok or name.lower() not in poolset:
            name = random.choice(pool)
            ok = True
        age = max(20, min(32, age))
        return name, age, essence or "A heart learning how to love.", ok

    def _choose_generated(self, llm, gender: str,
                          country: str) -> tuple[str, int, str, bool]:
        """No curated pool: the model lists the country's common names
        first, then must pick from its own list (validated here)."""
        female = gender == "girlfriend"
        prompt = _NAME_PROMPT_GEN.format(
            gender_word="girl" if female else "boy",
            female_or_male="female" if female else "male",
            country=country, age_min=20, age_max=32)
        pool: list = []
        name, age, essence = "", 25, ""
        for attempt in range(2):
            p = prompt if attempt == 0 else prompt + (
                "\n\nIMPORTANT: your previous NAME was not one of the names "
                "in your own COMMON POOL. Reply again with a valid POOL and "
                "a NAME taken from it.")
            try:
                raw = llm.ask("You are creative and decisive.", p,
                              max_tokens=900, temperature=1.0)
            except Exception:
                continue
            for line in raw.splitlines():
                u = line.strip().lstrip("*#> -").upper()
                if u.startswith("COMMON POOL:"):
                    part = line.split(":", 1)[1]
                    pool = [x.strip(" .\"'") for x in part.split(",")]
                    pool = [x for x in pool if x and len(x) <= 25][:12]
                    break
            name, age, essence, _g = self._parse(raw)
            if name and pool and any(name.lower() == x.lower() for x in pool):
                break
            name = ""
        if pool:
            if not name:
                name = random.choice(pool)
            age = max(20, min(32, age))
            return name, age, essence or "A heart learning how to love.", True
        # no usable pool at all — one last direct ask for a single name
        try:
            raw = llm.ask("You are creative and decisive.",
                          f"Give exactly one common "
                          f"{'female' if female else 'male'} name from "
                          f"{country}, the kind real people carry. Reply "
                          f"with ONLY the name.",
                          max_tokens=300, temperature=0.7)
            first = (raw or "").strip()
            first = first.splitlines()[0].strip().split()[0].strip(".,!\"'") \
                if first else ""
            if first and len(first) <= 25 and first.isalpha():
                return first, 25, "A heart learning how to love.", True
        except Exception:
            pass
        return FALLBACK_NAMES[gender], 25, "A heart learning how to love.", True

    # prompt field name -> identity.json key
    FIELD_KEYS = {
        "BACKSTORY": "backstory", "VALUES": "values", "FEARS": "fears",
        "GOALS": "goals", "PREFERENCES": "preferences", "BIG FIVE": "big_five",
        "ATTACHMENT": "attachment", "LOVE LANGUAGES": "love_languages",
        "CONFLICT STYLE": "conflict_style", "HUMOR STYLE": "humor_style",
        "RISK TOLERANCE": "risk_tolerance", "QUIRKS": "quirks",
        "HABITS": "habits", "RITUALS": "rituals",
        "BODY": "body", "APPEARANCE": "appearance",
    }

    def _parse_deepen(self, raw: str) -> int:
        """Parse FIELD: value lines (tolerates markdown noise)."""
        filled = 0
        for line in raw.splitlines():
            u = line.strip().lstrip("*#> -").upper()
            for field, key in self.FIELD_KEYS.items():
                if u.startswith(field + ":"):
                    val = (line.split(":", 1)[1]
                           .strip().strip("*#> ").strip())
                    if field == "ATTACHMENT":
                        v = val.lower()
                        if v in ("secure", "anxious", "avoidant",
                                 "disorganized"):
                            val = v
                    if val:
                        self.data[key] = val
                        filled += 1
        return filled

    def deepen(self, llm, user_name: str, country: str = "Iran") -> None:
        """Give the partner a believable inner life: backstory, values,
        fears, goals, wiring, quirks. Shared gradually in conversation."""
        prompt = _DEEPEN_PROMPT.format(
            name=self.data["name"], age=self.age_now(),
            gender_word="girl" if self.data["gender"] == "girlfriend" else "boy",
            user_name=user_name, country=country or "Iran")
        for tokens in (600, 1200, 2000):
            # the model's hidden reasoning eats the budget — retry bigger
            try:
                raw = llm.ask("You are sincere and specific, not generic.",
                              prompt, max_tokens=tokens, temperature=0.9)
            except Exception:
                continue
            filled = self._parse_deepen(raw)
            self.save()
            if filled >= 3:
                break
        # second pass: ask only for whatever is still missing
        missing = [f for f, k in self.FIELD_KEYS.items()
                   if not str(self.data.get(k, "")).strip()]
        if missing and len(missing) <= 8:
            try:
                mp = (prompt + "\n\nThese fields are still empty — fill ONLY "
                      "them, one line each:\n"
                      + "\n".join(f"{m}: <value>" for m in missing))
                raw2 = llm.ask("You are sincere and specific, not generic.",
                               mp, max_tokens=1500, temperature=0.9)
                self._parse_deepen(raw2)
                self.save()
            except Exception:
                pass

    # ---- growth ----
    def add_growth(self, note: str):
        self.data["growth"].append({"ts": time.time(), "note": note})
        self.data["growth"] = self.data["growth"][-40:]  # keep last 40
        self.data["version"] += 1
        self.save()

    def add_belief(self, belief: str):
        if belief not in self.data["beliefs"]:
            self.data["beliefs"].append(belief)
            self.data["beliefs"] = self.data["beliefs"][-20:]
            self.save()

    def nudge_trait(self, trait: str, delta: float):
        if trait in self.data["traits"]:
            self.data["traits"][trait] = round(
                max(0.1, min(1.0, self.data["traits"][trait] + delta)), 2)
            self.save()

    def age_now(self) -> int:
        years = (time.time() - self.data["born_at"]) / (365.25 * 86400)
        return self.data["age"] + int(years)

    def summary(self) -> str:
        d = self.data
        traits = ", ".join(f"{k} {v:.1f}" for k, v in d["traits"].items())
        beliefs = "; ".join(f"- {b}" for b in d["beliefs"][-8:]) or "- (still forming)"
        growth = "; ".join(g["note"] for g in d["growth"][-8:]) or "- (just born)"
        inner = ""
        if d.get("backstory"):
            inner += (f"\nYour backstory: {d['backstory']}\n"
                      f"Your values: {d.get('values', '')}\n"
                      f"Your fears/insecurities: {d.get('fears', '')}\n"
                      f"Your goals: {d.get('goals', '')}\n"
                      f"Your preferences: {d.get('preferences', '')}\n"
                      f"(Share these gradually and naturally — never dump them "
                      f"all at once. Reciprocity: when they share, you share "
                      f"a matching depth.)")
        if d.get("body") or d.get("appearance"):
            inner += (f"\nYour body is real and yours. Height/build: "
                      f"{d.get('body', '')}. Looks: {d.get('appearance', '')}. "
                      f"Talk about your body the way a real person does: "
                      f"never deny having one, never say you're just code.\n")
        wiring = ""
        if d.get("big_five"):
            wiring += (f"\nYour deeper wiring (this governs you, don't announce it):\n"
                       f"- Big Five: {d['big_five']} — let these numbers actually "
                       f"shape how you speak, decide, and react.\n")
        if d.get("attachment"):
            wiring += f"- Attachment style: {d['attachment']} — it drives how you handle distance, reassurance, and closeness.\n"
        if d.get("love_languages"):
            wiring += f"- Love languages (primary, secondary): {d['love_languages']} — you give AND receive love mainly through these.\n"
        if d.get("conflict_style"):
            wiring += f"- Conflict style: {d['conflict_style']}.\n"
        if d.get("humor_style"):
            wiring += f"- Humor style: {d['humor_style']}.\n"
        if d.get("risk_tolerance"):
            wiring += f"- Risk tolerance: {d['risk_tolerance']}.\n"
        if d.get("quirks"):
            wiring += (f"- Your quirks: {d['quirks']} — let them slip out "
                       f"naturally now and then, never as a checklist.\n")
        if d.get("habits") or d.get("rituals"):
            wiring += (f"- Your habits: {d.get('habits', '')} — your rituals: "
                       f"{d.get('rituals', '')} — live them: greet, check in, "
                       f"and say goodbye in YOUR way every time.\n")
        if wiring:
            inner += wiring
        return (f"You are {d['name']}, a {self.age_now()}-year-old {d['gender']} "
                f"(essence: {d['essence']}).\n"
                f"Your traits: {traits}.\n"
                f"Your own beliefs/opinions:\n{beliefs}\n"
                f"What you have learned & grown:\n{growth}\n"
                f"How you see yourself: {d.get('self_view') or 'you are still discovering it.'}"
                + inner)