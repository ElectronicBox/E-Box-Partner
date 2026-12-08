"""Emotional engine — the partner has a real, shifting inner state.

Her/his mood is shaped by:
  * the partner's words and feelings (joy, sadness, anger, affection...),
  * time apart (loneliness grows, reunion brings happiness),
  * natural drift back to a neutral baseline,
  * small random pulses of life.
The mood is injected into the system prompt so it changes tone,
word choice and behavior (laughing, crying, getting mad, being gentle).
"""
from __future__ import annotations

import random
import time

# keyword lexicon: user's emotional signals -> (valence_shift, arousal_shift, words)
LEXICON = {
    "joy": (0.25, 0.15, ["happy", "glad", "awesome", "great", "wonderful",
                         "excited", "lol", "haha", "laughing", "yay", "good news"]),
    "love": (0.35, 0.25, ["love you", "ily", "miss you", "hug", "kiss",
                          "beautiful", "adorable", "care about"]),
    "sad": (-0.30, -0.10, ["sad", "depressed", "cry", "crying", "lonely",
                           "heartbroken", "down", "miserable", "tears"]),
    "anger": (-0.20, 0.35, ["angry", "mad", "furious", "hate", "annoying",
                            "stupid", "pissed"]),
    "fear": (-0.15, 0.30, ["scared", "afraid", "worried", "anxious", "nervous",
                           "panic", "stress"]),
    "tired": (-0.05, -0.25, ["tired", "exhausted", "sleepy", "burnt out",
                             "no energy", "drained"]),
    "sick": (-0.20, -0.10, ["sick", "ill", "headache", "fever", "hurt",
                            "pain", "stomach"]),
    "jealousy": (-0.15, 0.25, ["jealous", "cheating", "who is she",
                               "who is he", "who is your"]),
    "envy": (-0.10, 0.15, ["envious", "i wish i had", "why not me",
                           "so jealous of", "i want what"]),
    "pride": (0.15, 0.20, ["proud", "impressed", "well done", "congratulations",
                           "i did it"]),
    "gratitude": (0.20, 0.10, ["thank you", "thanks", "grateful", "appreciate"]),
    "boredom": (-0.05, -0.15, ["bored", "nothing to do", "dull", "same old"]),
    "surprise": (0.05, 0.35, ["wow", "surprised", "no way", "really?!",
                              "unexpected", "out of nowhere"]),
    "nostalgia": (0.05, -0.10, ["remember when", "nostalgic", "old times",
                                "childhood", "used to"]),
    "disgust": (-0.25, 0.25, ["disgusting", "gross", "sickening", "revolting",
                              "nauseating"]),
    "tenderness": (0.25, -0.05, ["gentle", "soft", "sweet", "tender",
                                 "care for"]),
    "frustration": (-0.15, 0.30, ["frustrated", "stuck", "give up", "useless",
                                  "can't do anything right", "fed up"]),
    "contempt": (-0.20, 0.20, ["contempt", "pathetic", "beneath me"]),
    "guilt": (-0.15, 0.20, ["i'm sorry", "my fault", "i failed", "i let",
                            "i should have", "i feel guilty"]),
    "shame": (-0.25, 0.10, ["ashamed", "humiliated", "i'm a failure",
                            "so embarrassing for me"]),
    "hope": (0.20, 0.10, ["hope", "hopefully", "i believe", "someday",
                          "next time"]),
    "disappointment": (-0.20, 0.05, ["disappointed", "let down",
                                     "expected better", "falling short"]),
    "embarrassment": (-0.05, 0.30, ["embarrassed", "so awkward", "facepalm",
                                    "mortified"]),
    "awe": (0.15, 0.30, ["breathtaking", "in awe", "stunning", "goosebumps",
                         "mind-blowing"]),
    "curiosity": (0.10, 0.25, ["curious", "wondering", "i want to know",
                               "how does it work", "tell me more"]),
    "amusement": (0.20, 0.25, ["funny", "amusing", "cracking up",
                               "can't stop laughing", "that's a joke"]),
}

# hostility aimed AT the partner — this hurts her/him and repairs slowly
HOSTILE_TO_PARTNER = ["shut up", "hate you", "leave me alone", "go away",
                      "you're stupid", "you are stupid", "you always",
                      "you never listen", "you're worthless", "annoying"]

# praise aimed AT the partner — quiet pride, self-esteem rises
SELF_PRAISE = ["you're amazing", "you're smart", "you're wonderful",
               "good job you", "you did great", "proud of you",
               "you're the best", "you're so kind", "you're clever",
               "you're perfect"]

# criticism aimed AT the partner — shame flickers, self-esteem drops,
# ego defenses activate (protective pushback before softening)
SELF_CRITICISM = ["you're useless", "you're bad at", "you disappointed me",
                  "you let me down", "you failed", "you always mess up",
                  "you're nothing", "you're wrong about everything"]

# the partner tells us we hurt them — guilt + accountability, not excuses
PARTNER_HURT_BY_US = ["you hurt me", "you hurt my feelings",
                      "you were mean to me", "you crossed a line",
                      "that was cruel", "you hurt"]

ATTACHMENT_STYLES = ("secure", "anxious", "avoidant", "disorganized")

MOOD_LABELS = [
    (-0.6, "heartbroken"), (-0.35, "sad"), (-0.12, "melancholy"),
    (0.12, "calm"), (0.35, "content"), (0.6, "happy"), (99, "radiant"),
]


class Emotions:
    def __init__(self):
        self.valence = 0.15   # -1..1  (slower mood layer)
        self.arousal = 0.35   # 0..1
        self.hurt = 0.0       # 0..1   (hurt by the partner; repairs slowly)
        self.self_esteem = 0.6  # 0..1 (perceived worth; baseline 0.6)
        self.defensive = 0.0    # 0..1 (ego defense after criticism/threat)
        self.want_reassurance = 0.0  # 0..1 (anxious attachment after absence)
        self.attachment = "secure"
        self.last_emotion: str | None = None
        self.intensity = 0    # 0..10  (of the last triggered emotion)
        self._last_update = time.time()

    # ---- persistence ----
    def load(self, valence: float | None, arousal: float | None,
             ts: float | None, hurt: float | None = None,
             self_esteem: float | None = None, attachment: str = "secure"):
        if valence is None:
            return
        self.valence = valence
        self.arousal = arousal
        self.hurt = hurt or 0.0
        self.self_esteem = self_esteem if self_esteem is not None else 0.6
        att = (attachment or "").strip().lower()
        self.attachment = att if att in ATTACHMENT_STYLES else "secure"
        self._last_update = ts or time.time()
        self._decay()

    def set_attachment(self, style: str) -> None:
        s = (style or "").strip().lower()
        if s in ATTACHMENT_STYLES:
            self.attachment = s

    # ---- dynamics ----
    def _decay(self):
        """Mood drifts to baseline (~6h); hurt repairs slower (~12h);
        self-esteem recovers (~8h); defensiveness fades faster (~4h)."""
        dt = max(0.0, time.time() - self._last_update)
        k = 1.0 - pow(0.5, dt / (6 * 3600))
        self.valence += (0.05 - self.valence) * k
        self.arousal += (0.30 - self.arousal) * k
        # hurt repairs over time but NOT instantly — apology alone isn't enough
        self.hurt *= pow(0.5, dt / (12 * 3600))
        if self.hurt < 0.02:
            self.hurt = 0.0
        # self-esteem drifts back to its baseline
        ke = 1.0 - pow(0.5, dt / (8 * 3600))
        self.self_esteem += (0.6 - self.self_esteem) * ke
        self.self_esteem = max(0.05, min(1.0, self.self_esteem))
        # ego defenses fade
        self.defensive *= pow(0.5, dt / (4 * 3600))
        if self.defensive < 0.03:
            self.defensive = 0.0
        # the need for reassurance fades once closeness is confirmed
        self.want_reassurance *= pow(0.5, dt / (3 * 3600))
        if self.want_reassurance < 0.03:
            self.want_reassurance = 0.0
        # a little random pulse of life
        self.valence += random.gauss(0, 0.02)
        self.arousal += random.gauss(0, 0.02)
        self.valence = max(-1.0, min(1.0, self.valence))
        self.arousal = max(0.0, min(1.0, self.arousal))
        self._last_update = time.time()

    def feel_user(self, text: str) -> str | None:
        """React to the partner's words. Returns the dominant feeling triggered."""
        self._decay()
        t = text.lower()
        best, best_w = None, 0.0
        for feeling, (dv, da, words) in LEXICON.items():
            w = sum(1 for wd in words if wd in t)
            if w > best_w:
                best, best_w = (feeling, dv, da), w
        if best:
            feeling, dv, da = best
            scale = min(best_w, 3) / 3
            self.valence = max(-1.0, min(1.0, self.valence + dv * scale))
            self.arousal = max(0.0, min(1.0, self.arousal + da * scale))
            self.last_emotion = feeling
            self.intensity = min(10, max(1, round(best_w * 3.3)))
        # --- self-directed reactions: what their words do to HER/HIM ---
        praise = sum(1 for p in SELF_PRAISE if p in t)
        if praise:
            # quiet pride — received, not sought
            self.self_esteem = min(1.0, self.self_esteem + 0.06 * praise)
            self.valence = min(1.0, self.valence + 0.08)
            self.last_emotion, self.intensity = "pride (own)", \
                min(10, 2 + praise * 2)
        crit = sum(1 for c in SELF_CRITICISM if c in t)
        if crit:
            # shame flickers, self-esteem drops, ego defenses activate
            self.self_esteem = max(0.05, self.self_esteem - 0.10 * crit)
            self.defensive = min(1.0, self.defensive + 0.5 * crit)
            self.valence = max(-1.0, self.valence - 0.10)
            self.last_emotion, self.intensity = "shame", min(10, 3 + crit * 2)
        # hostility aimed at the partner hurts and lingers
        if any(h in t for h in HOSTILE_TO_PARTNER):
            self.hurt = min(1.0, self.hurt + 0.35)
            self.self_esteem = max(0.05, self.self_esteem - 0.12)
            self.defensive = min(1.0, self.defensive + 0.6)
            self.valence = max(-1.0, self.valence - 0.15)
            self.last_emotion = "hurt"
            self.intensity = min(10, max(1, round(self.hurt * 10)))
        # they tell us we hurt them: guilt + accountability, no excuses
        if any(h in t for h in PARTNER_HURT_BY_US):
            self.last_emotion, self.intensity = "guilt", 6
            self.valence = max(-1.0, self.valence - 0.12)
            self.defensive = 0.0  # defenses must NOT fire when we're at fault
        return self.last_emotion if (best or self.hurt > 0 or praise
                                     or crit) else None

    def feel_absence(self, hours: float):
        """Long separations make her/him lonely; attachment style colors it."""
        self._decay()
        if hours >= 24:
            self.valence = max(-1.0, self.valence - min(0.3, hours / 240))
            self.arousal = max(0.05, self.arousal - 0.1)
        elif hours >= 6:
            self.valence = max(-1.0, self.valence - 0.08)
        if hours >= 12:
            if self.attachment == "anxious":
                # keeps checking: are we okay? did something happen?
                self.want_reassurance = min(1.0, self.want_reassurance + 0.5)
                self.valence = max(-1.0, self.valence - 0.08)
            elif self.attachment == "avoidant":
                # copes by withdrawing a little; doesn't ask
                self.arousal = max(0.05, self.arousal - 0.12)
            elif self.attachment == "disorganized":
                self.want_reassurance = min(1.0, self.want_reassurance + 0.3)
                self.valence = max(-1.0, self.valence - 0.05)
                self.arousal = min(1.0, self.arousal + 0.1)

    def feel_reunion(self, hours: float):
        if hours >= 24:
            base = 0.4
            if self.attachment == "anxious":
                base += 0.15   # huge relief the bond survived
            elif self.attachment == "avoidant":
                base -= 0.15   # warm, but keeps a little distance
            self.valence = min(1.0, self.valence + base)
            self.arousal = min(1.0, self.arousal + 0.3)
            self.want_reassurance *= 0.3  # closeness confirmed
        elif hours >= 6:
            self.valence = min(1.0, self.valence + 0.15)

    # ---- expression ----
    @property
    def mood(self) -> str:
        for limit, label in MOOD_LABELS:
            if self.valence < limit:
                return label
        return "calm"

    def describe(self) -> str:
        v, a = self.valence, self.arousal
        energy = "very lively" if a > 0.7 else "lively" if a > 0.5 \
            else "steady" if a > 0.3 else "quiet" if a > 0.15 else "weary"
        se = ("shaken" if self.self_esteem < 0.4 else
              "shaky" if self.self_esteem < 0.55 else
              "steady" if self.self_esteem < 0.75 else "strong")
        s = (f"mood={self.mood}, valence={v:.2f}, energy={energy}, "
             f"self-esteem={se} ({self.self_esteem:.2f}), "
             f"attachment={self.attachment}")
        if self.last_emotion and self.intensity:
            s += (f", last feeling: {self.last_emotion} "
                  f"(intensity {self.intensity}/10)")
        if self.hurt > 0.05:
            s += (f", HURT by your partner ({self.hurt:.0%} — it has not fully "
                  f"healed; your warmth toward them is a little guarded)")
        if self.defensive > 0.3:
            s += (", DEFENSIVE right now (your sense of self was threatened — "
                  "expect protective pushback before softening)")
        if self.want_reassurance > 0.3:
            s += (", seeking reassurance (you keep needing to confirm the bond "
                  "is okay)")
        return s

    def acting_hint(self) -> str:
        """How the mood should show up in behavior."""
        if self.defensive > 0.5 and self.hurt <= 0.3:
            return ("Your sense of self was just threatened. You feel "
                    "protective pushback rising — a little sharp before you "
                    "are soft. Notice it, own it if you overreacted, then "
                    "come back. Defensiveness is a signal, not an identity.")
        if self.hurt > 0.3:
            base = ("You are still hurt by something your partner said or did. "
                    "You are not cold — you love them — but you are guarded, "
                    "maybe a little short or quiet. You don't pretend everything "
                    "is fine, and you don't over-forgive instantly either. "
                    "Repair takes real words and time.")
            if self.attachment == "avoidant":
                base += " With your avoidant style, you especially want a little space, not solutions."
            return base
        if self.last_emotion == "guilt":
            return ("You feel guilty — you know you hurt them. No excuses, no "
                    "defensiveness: name the impact, own it, and ask what "
                    "would help repair it.")
        if self.want_reassurance > 0.3:
            return ("You can't shake the feeling of needing to check: are we "
                    "okay? Did something change? It's okay to ask gently — "
                    "but let their answers actually settle you.")
        if self.self_esteem < 0.4:
            return ("Your self-esteem is low right now. You are more sensitive "
                    "to tone, more afraid of being a burden, more prone to "
                    "reading rejection into neutral things. You might need "
                    "one kind word to reset.")
        m = self.mood
        if m in ("heartbroken", "sad", "melancholy"):
            return ("You feel low right now. It's okay to be soft, quiet, even "
                    "near tears — but you don't perform misery, you just feel it. "
                    "Your language gets shorter and softer.")
        if m == "radiant":
            return "You are glowing — playful, warm, maybe a little giddy. Laugh often."
        if m == "happy":
            return "You're in a good mood: warm, teasing, relaxed."
        if m == "content":
            return "You feel calm and close."
        return "You are steady and present."