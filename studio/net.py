"""Small HTTP layer with retries. Never logs headers, tokens or bodies."""
from __future__ import annotations

import json
import random
import time
import urllib.error
import urllib.request


class ApiError(RuntimeError):
    def __init__(self, status, where, detail=""):
        self.status = status
        super().__init__(f"{where} failed with HTTP {status}" + (f": {detail}" if detail else ""))


def http(method, url, headers=None, body=None, timeout=180):
    """(status, headers, bytes). Swappable in tests."""
    if not url.startswith("https://"):
        raise ValueError("only https is allowed")
    data = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
    h = dict(headers or {})
    if isinstance(body, (dict, list)):
        h.setdefault("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h, method=method), timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, e.read()


def request(method, url, headers=None, body=None, *, where="request", tries=5, send=None, sleep=time.sleep, retry_unsafe=True):
    """Retry 429 and 5xx with backoff, honouring Retry-After. Set retry_unsafe=False for calls that must not repeat."""
    send = send or http
    last = None
    for k in range(tries):
        try:
            st, hd, data = send(method, url, headers, body)
        except OSError as e:
            last = ApiError(0, where, type(e).__name__)
            if not retry_unsafe:
                raise last from None
            sleep(min(2 ** k + random.random(), 60))
            continue
        if st < 300 or st == 308:
            return st, hd, data
        last = ApiError(st, where, _reason(data))
        if st != 429 and not (st >= 500 and retry_unsafe):
            raise last
        wait = hd.get("retry-after", "")
        sleep(min(float(wait), 120) if wait.replace(".", "", 1).isdigit() else min(2 ** k + random.random(), 60))
    raise last


def _reason(data):
    try:
        d = json.loads(data)
        d = d.get("detail") or d.get("error") or d
        if isinstance(d, dict):
            d = d.get("status") or d.get("message") or d.get("type") or ""
        return str(d)[:160]
    except (ValueError, AttributeError):
        return ""
