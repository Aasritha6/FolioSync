"""Market data through Anakin Wire.

A wire call is asynchronous: POST a task, get a poll URL back, poll until the
job is completed or failed. Results are cached for a few minutes so the UI
doesn't re-trigger slow scrapes on every rerun.
"""
from __future__ import annotations

import os
import time
from datetime import date, timedelta

import httpx

BASE = "https://anakin.io"
CACHE_TTL_S = 300
_cache: dict[tuple, tuple[float, object]] = {}


class MarketDataError(RuntimeError):
    pass


def call_wire(action_id: str, params: dict | None = None, timeout_s: float = 40, poll_every_s: float = 2) -> object:
    key = os.getenv("ANAKIN_API_KEY")
    if not key:
        raise MarketDataError("ANAKIN_API_KEY is not set")

    cache_key = (action_id, tuple(sorted((params or {}).items())))
    hit = _cache.get(cache_key)
    if hit and time.time() - hit[0] < CACHE_TTL_S:
        return hit[1]

    headers = {"X-API-Key": key}
    with httpx.Client(timeout=20) as client:
        resp = client.post(f"{BASE}/v1/wire/task", headers=headers, json={"action_id": action_id, "params": params or {}})
        if resp.status_code >= 400:
            raise MarketDataError(f"{action_id}: HTTP {resp.status_code}")
        job = resp.json()

        if "poll_url" not in job:
            result = job.get("data", job)
        else:
            deadline = time.time() + timeout_s
            while True:
                if time.time() > deadline:
                    raise MarketDataError(f"{action_id}: timed out after {timeout_s:.0f}s")
                time.sleep(poll_every_s)
                status = client.get(f"{BASE}{job['poll_url']}", headers=headers).json()
                if status.get("status") == "completed":
                    result = status.get("data", {})
                    if isinstance(result, dict) and "data" in result:
                        result = result["data"]
                    break
                if status.get("status") == "failed":
                    raise MarketDataError(f"{action_id}: job failed")

    _cache[cache_key] = (time.time(), result)
    return result


def headlines(limit: int = 8) -> list[str]:
    data = call_wire("mc_news")
    items = data if isinstance(data, list) else (data.get("news") or data.get("articles") or data.get("data") or [])
    titles = [i.get("title") or i.get("headline") for i in items if isinstance(i, dict)]
    return [t for t in titles if t][:limit]


def ipos() -> object:
    return call_wire("mc_ipo")


def market_breadth() -> object:
    return call_wire("et_advance_decline")


def week52_highs() -> object:
    return call_wire("nse_52week_highlow")


def forex_reserves() -> object:
    today = date.today()
    return call_wire("act_data_rbi_org_in_foreign_exchange_reserves", {
        "fx_component": "TR",
        "currency_code": "USD",
        "from_date": f"{today - timedelta(days=365)} 00:00:00",
        "to_date": f"{today} 00:00:00",
        "frequency": "Weekly",
    })


def company_announcements(symbol: str) -> object:
    return call_wire("scr_company_documents", {"company": symbol, "consolidated": True})
