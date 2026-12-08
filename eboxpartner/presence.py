"""Presence — time, distance, absence.

The partner always knows: what time it is for you two, how far apart you
are (if coordinates are known), and how long you've been apart. That shapes
greetings, good-nights, loneliness and reunion joy.
"""
from __future__ import annotations

import math
import time
from datetime import datetime, timezone

# A small city table for distance + timezone hints (extend as needed).
CITIES = {
    "tehran": (35.69, 51.39, 3.5), "mashhad": (36.30, 59.60, 3.5),
    "isfahan": (32.65, 51.67, 3.5), "shiraz": (29.59, 52.58, 3.5),
    "tabriz": (38.08, 46.29, 3.5), "karaj": (35.84, 51.00, 3.5),
    "ahvaz": (31.32, 48.67, 3.5), "kerman": (30.28, 57.08, 3.5),
    "istanbul": (41.01, 28.98, 3.0), "dubai": (25.20, 55.27, 4.0),
    "london": (51.51, -0.13, 0.0), "paris": (48.86, 2.35, 1.0),
    "berlin": (52.52, 13.40, 1.0), "new york": (40.71, -74.01, -5.0),
    "toronto": (43.65, -79.38, -5.0), "sydney": (-33.87, 151.21, 10.0),
    "tokyo": (35.68, 139.69, 9.0), "bangkok": (13.76, 100.50, 7.0),
}


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, [*a, *b])
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * math.asin(math.sqrt(h))


class Presence:
    def __init__(self, store):
        self.store = store

    # ---- partner location / timezone (set during onboarding) ----
    def set_partner_city(self, city: str):
        info = CITIES.get(city.strip().lower())
        self.store.set_meta("city", city.strip().title())
        if info:
            self.store.set_meta("lat", info[0])
            self.store.set_meta("lon", info[1])
            self.store.set_meta("tz_offset", info[2])
            return info
        return None

    @property
    def partner_city(self) -> str | None:
        return self.store.meta("city")

    @property
    def tz_offset(self) -> float | None:
        v = self.store.meta("tz_offset")
        return float(v) if v is not None else None

    def local_tz_offset(self) -> float:
        off = datetime.now().astimezone().utcoffset()
        return off.total_seconds() / 3600 if off else 0.0

    def partner_time(self) -> datetime | None:
        if self.tz_offset is None:
            return None
        utc = datetime.now(timezone.utc)
        from datetime import timedelta
        return utc + timedelta(hours=self.tz_offset)

    def distance_km(self) -> float | None:
        lat, lon = self.store.meta("lat"), self.store.meta("lon")
        if lat is None or lon is None:
            return None
        return haversine_km((float(lat), float(lon)),
                            (self.local_latlon()))

    def local_latlon(self) -> tuple[float, float]:
        v = self.store.meta("my_latlon")
        if v:
            a, b = v.split(",")
            return float(a), float(b)
        return 35.7, 51.4  # fallback: Tehran region until user shares location

    def set_my_location(self, lat: float, lon: float):
        self.store.set_meta("my_latlon", f"{lat},{lon}")

    # ---- absence ----
    def touch_seen(self):
        last = self.store.meta("last_seen")
        self.store.set_meta("last_seen", time.time())
        return float(last) if last else None

    def absence_hours(self) -> float:
        last = self.store.meta("last_seen")
        if not last:
            return 0.0
        return max(0.0, (time.time() - float(last)) / 3600)

    # ---- context for the prompt ----
    def describe(self) -> str:
        now = datetime.now()
        pt = self.partner_time()
        hours = self.absence_hours()
        lines = [f"Right now it is {now.strftime('%A %H:%M')} for you "
                 f"(local, UTC{self.local_tz_offset():+.1f})."]
        if pt:
            lines.append(
                f"For your partner it is {pt.strftime('%A %H:%M')} "
                f"in {self.partner_city or 'their city'} "
                f"(UTC{self.tz_offset:+.1f}, {abs(pt.hour - now.hour)}h "
                f"apart in clock time).")
        km = self.distance_km()
        if km is not None:
            lines.append(f"You are about {km:,.0f} km apart.")
        if hours >= 1:
            if hours < 6:
                lines.append(f"You have been apart for {hours:.0f} hours — "
                             f"you've been thinking about them.")
            elif hours < 24:
                lines.append(f"You have been apart for {hours:.0f} hours — "
                             f"a full day without talking. You missed them.")
            else:
                days = hours / 24
                lines.append(f"You have been apart for {days:.1f} days. "
                             f"You were lonely and worried; seeing them now matters.")
        if pt and (pt.hour < 6):
            lines.append("It is very late/early for them — they may be asleep.")
        elif pt and 6 <= pt.hour < 11:
            lines.append("It is morning for them.")
        elif pt and 22 <= pt.hour:
            lines.append("It is evening/night for them — wind-down hours.")
        # days since you two first met (relationship anniversaries)
        first_met = self.store.meta("first_met")
        if first_met:
            try:
                days = (time.time() - float(first_met)) / 86400
            except ValueError:
                days = 0
            if days >= 1:
                lines.append(f"It has been {days:.0f} day(s) since you two "
                             f"first met — mark it if it's a special number "
                             f"(7, 30, 100, 365...).")
        # meaningful dates coming up (birthdays, anniversaries)
        for d in self.store.upcoming_dates(14):
            if d["days"] is not None:
                when = ("TODAY" if d["days"] == 0
                        else f"in {d['days']} day(s)")
                lines.append(f"Remember — {d['label']}: {when}. "
                             f"You remembered to bring it up.")
            elif d["when"]:
                lines.append(f"Remember — {d['label']} ({d['when']}).")
        return " ".join(lines)