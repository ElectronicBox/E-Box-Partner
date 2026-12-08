"""LLM client — talks to the locally running qwen4 server served by Strata.

The Strata API port can change between Strata sessions, so we:
  1. try EBOX_API_URL env var,
  2. try the last known URL saved in config.json,
  3. scan local ports for an OpenAI-compatible endpoint serving our model.
The working URL is cached back into config.json.
"""
from __future__ import annotations

import json
import os
import socket
import urllib.request
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_DIR / "config.json"

DEFAULTS = {
    "api_url": "http://127.0.0.1:47831/v1",
    "model": "qwen4-35b-a3b-ud-q4_k_xl",
    "temperature": 0.9,
    # qwen4 is a reasoning model: hidden reasoning_content counts against
    # max_tokens. Too small a budget truncates the real answer (often to
    # nothing). 1500 leaves room for reasoning + a full conversational reply.
    "max_tokens": 1500,
}


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except Exception:
            pass
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def _probe(url: str, timeout: float = 2.0) -> bool:
    """Return True if `url` (…/v1) serves an OpenAI-compatible model list."""
    try:
        req = urllib.request.Request(url.rstrip("/") + "/models")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        return bool(data.get("data"))
    except Exception:
        return False


def _scan_ports(timeout: float = 0.25) -> str | None:
    """Fast scan of localhost for a Strata-served OpenAI API."""
    import concurrent.futures as cf

    def try_port(p: int) -> str | None:
        try:
            with socket.create_connection(("127.0.0.1", p), timeout=timeout):
                pass
        except OSError:
            return None
        url = f"http://127.0.0.1:{p}/v1"
        return url if _probe(url, timeout=1.5) else None

    with cf.ThreadPoolExecutor(max_workers=128) as ex:
        for res in ex.map(try_port, range(1024, 65535)):
            if res:
                return res
    return None


def resolve_endpoint(cfg: dict) -> str:
    """Find a working API base URL, caching it in config."""
    candidates = []
    env = os.environ.get("EBOX_API_URL")
    if env:
        candidates.append(env)
    candidates.append(cfg.get("api_url", DEFAULTS["api_url"]))
    for c in candidates:
        if _probe(c):
            if c != cfg.get("api_url"):
                cfg["api_url"] = c
                save_config(cfg)
            return c.rstrip("/")
    found = _scan_ports()
    if found:
        cfg["api_url"] = found
        save_config(cfg)
        return found
    raise RuntimeError(
        "Could not find the qwen4 server. Make sure Strata is running "
        "(it serves the model locally), or set EBOX_API_URL manually."
    )


class LLM:
    def __init__(self, cfg: dict | None = None):
        self.cfg = cfg or load_config()
        self.base = resolve_endpoint(self.cfg)

    def api_key(self) -> str:
        """Optional API key: EBOX_API_KEY env (set by start.bat) or config.
        Placeholder values are ignored so local keyless servers keep working."""
        k = (os.environ.get("EBOX_API_KEY") or self.cfg.get("api_key") or "")
        k = k.strip()
        if not k or "replace" in k.lower():
            return ""
        return k

    def chat(self, messages: list[dict], max_tokens: int | None = None,
             temperature: float | None = None, extra: dict | None = None) -> str:
        budget = max_tokens or self.cfg.get("max_tokens", DEFAULTS["max_tokens"])
        temperature = temperature if temperature is not None \
            else self.cfg.get("temperature", DEFAULTS["temperature"])
        last_err = None
        for _ in range(3):
            body = {
                "model": self.cfg.get("model", DEFAULTS["model"]),
                "messages": messages,
                "max_tokens": budget,
                "temperature": temperature,
                "stream": False,
            }
            if extra:
                body.update(extra)
            headers = {"Content-Type": "application/json"}
            key = self.api_key()
            if key:
                headers["Authorization"] = "Bearer " + key
            req = urllib.request.Request(
                self.base + "/chat/completions",
                data=json.dumps(body).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=300) as r:
                    out = json.loads(r.read().decode("utf-8", "replace"))
                content = (out["choices"][0]["message"].get("content")
                           or "").strip()
                if content:
                    return content
                # Empty answer: the model's hidden reasoning consumed the
                # whole budget. Double it and try again.
                budget *= 2
            except Exception as e:  # noqa: BLE001
                last_err = e
                budget *= 2
        if last_err:
            raise RuntimeError(f"qwen4 server error: {last_err}")
        return ""

    def ask(self, system: str, user: str, **kw) -> str:
        return self.chat(
            [{"role": "system", "content": system},
             {"role": "user", "content": user}], **kw)