"""pelosi — Optional Congressional Disclosure Intelligence Wrapper (Free Public S3 Feeds).

Fetches real congressional trading disclosures directly from free public JSON feeds:
- House Stock Watcher S3 JSON
- Senate Stock Watcher S3 JSON

Requires NO paid API keys. Completely non-blocking (soft-fail): if any feed
returns 403, times out, or fails to parse, logs a soft warning and returns a
neutral, empty state without ever raising an exception or halting the desk.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List

import httpx

logger = logging.getLogger(__name__)

US_EQUITY_VENUES = {"us_equities", "us_equity", "nyse", "nasdaq", "equities"}
CACHE_TTL_SEC = 1800.0
CAPITOL_WATCH_URL = "https://www.capitolstockwatch.com/data/trades.json"
HOUSE_FEED_URL = (
    "https://house-stock-watcher-data.s3-us-west-2.amazonaws.com/data/all_transactions.json"
)
SENATE_FEED_URL = (
    "https://senate-stock-watcher-data.s3-us-west-2.amazonaws.com/aggregate/all_transactions.json"
)

_CACHE: Dict[str, tuple[float, Dict[str, Any]]] = {}
_FEED_CACHE: Dict[str, Any] = {
    "ts": 0.0,
    "rows": [],
    "sources": [],
}


def _normalize_ticker(symbol: str) -> str:
    clean = (symbol or "").upper().strip()
    for sep in ("/", ":", "-"):
        if sep in clean:
            clean = clean.split(sep)[0]
    for suffix in (".NS", ".BO", ".SI", ".TO", ".L"):
        if clean.endswith(suffix):
            clean = clean[: -len(suffix)]
    return clean


def _extract_amount_weight(amount: str) -> float:
    text = (amount or "").lower().replace(",", "").replace("$", "")
    if "5000000" in text:
        return 1.0
    if "1000000" in text:
        return 0.85
    if "500000" in text:
        return 0.7
    if "250000" in text:
        return 0.55
    if "100000" in text:
        return 0.4
    if "50000" in text:
        return 0.25
    return 0.15


def _neutral_state(
    symbol: str,
    venue: str,
    status: str,
    source: str,
    summary: str,
) -> Dict[str, Any]:
    return {
        "symbol": symbol,
        "venue": venue,
        "status": status,
        "source": source,
        "bias": "NEUTRAL",
        "netScoreDelta": 0.0,
        "summary": summary,
        "buyCount": 0,
        "sellCount": 0,
        "disclosures": [],
        "updatedUtc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def _summarize_disclosures(
    symbol: str,
    venue: str,
    source: str,
    disclosures: List[Dict[str, Any]],
) -> Dict[str, Any]:
    if not disclosures:
        return _neutral_state(
            symbol=symbol,
            venue=venue,
            status="NO_DISCLOSURES",
            source=source,
            summary=f"No recent House/Senate disclosures matched {symbol}.",
        )

    buy_w = 0.0
    sell_w = 0.0
    buy_count = 0
    sell_count = 0
    for d in disclosures:
        tx = str(d.get("transactionType", "")).lower()
        w = _extract_amount_weight(str(d.get("amountRange", "")))
        if "purchase" in tx or "buy" in tx:
            buy_count += 1
            buy_w += w
        elif "sale" in tx or "sell" in tx:
            sell_count += 1
            sell_w += w

    raw_delta = (buy_w - sell_w) * 4.5
    net_delta = round(max(-8.0, min(8.0, raw_delta)), 2)
    bias = "BULLISH" if net_delta > 0.75 else ("BEARISH" if net_delta < -0.75 else "NEUTRAL")
    return {
        "symbol": symbol,
        "venue": venue,
        "status": "MATCHED",
        "source": source,
        "bias": bias,
        "netScoreDelta": net_delta,
        "summary": (
            f"{len(disclosures)} filing(s) for {symbol}: "
            f"{buy_count} purchase / {sell_count} sale ({bias}, Δ{net_delta:+.2f})."
        ),
        "buyCount": buy_count,
        "sellCount": sell_count,
        "disclosures": disclosures[:10],
        "updatedUtc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


async def _fetch_public_s3_rows(force: bool = False) -> tuple[List[Dict[str, Any]], List[str]]:
    """Fetch House + Senate Stock Watcher public S3 JSON feeds (never raises)."""
    now = time.time()
    if not force and _FEED_CACHE["rows"] and (now - float(_FEED_CACHE["ts"]) < CACHE_TTL_SEC):
        return _FEED_CACHE["rows"], _FEED_CACHE["sources"]

    combined: List[Dict[str, Any]] = []
    sources: List[str] = []
    headers = {"User-Agent": "QuantDesk/2.0 (PublicDisclosureReader)", "Accept": "application/json"}

    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True, headers=headers) as client:
        for label, url, person_key, from_start in (
            ("CAPITOL_STOCK_WATCH", CAPITOL_WATCH_URL, "filer_name", True),
            ("HOUSE_STOCK_WATCHER", HOUSE_FEED_URL, "representative", False),
            ("SENATE_STOCK_WATCHER", SENATE_FEED_URL, "senator", False),
        ):
            try:
                resp = await client.get(url)
                if resp.status_code != 200:
                    logger.warning(
                        "Pelosi feed unavailable — skipping optional context (%s HTTP %s).",
                        label,
                        resp.status_code,
                    )
                    continue
                raw = resp.json()
                if not isinstance(raw, list):
                    logger.warning(
                        "Pelosi feed unavailable — skipping optional context (%s unexpected JSON).",
                        label,
                    )
                    continue
                sources.append(label)
                rows_slice = raw[:2000] if from_start else raw[-1500:]
                for row in rows_slice:
                    if not isinstance(row, dict):
                        continue
                    ticker = str(row.get("ticker") or "").upper().strip()
                    if not ticker or ticker in {"--", "NULL", "NONE"}:
                        continue
                    combined.append(
                        {
                            "representative": str(
                                row.get(person_key)
                                or row.get("filer_name")
                                or row.get("representative")
                                or row.get("senator")
                                or "Member"
                            ),
                            "ticker": ticker,
                            "transactionType": str(
                                row.get("transaction_type") or row.get("type") or "Unknown"
                            ),
                            "amountRange": str(
                                row.get("amount_range_label") or row.get("amount") or ""
                            ),
                            "transactionDate": str(row.get("transaction_date") or ""),
                            "disclosureDate": str(
                                row.get("filing_date") or row.get("disclosure_date") or ""
                            ),
                            "party": str(row.get("party") or ""),
                            "source": label,
                        }
                    )
                if combined and label == "CAPITOL_STOCK_WATCH":
                    break
            except Exception as exc:
                logger.warning(
                    "Pelosi feed unavailable — skipping optional context (%s: %s).",
                    label,
                    type(exc).__name__,
                )

    if combined:
        _FEED_CACHE["ts"] = now
        _FEED_CACHE["rows"] = combined
        _FEED_CACHE["sources"] = sources
    return combined, sources


async def fetch_pelosi_context(
    venue: str,
    symbol: str,
    force: bool = False,
) -> Dict[str, Any]:
    """Fetch optional congressional disclosure context from free public S3 feeds.

    Soft-fails gracefully on any network, HTTP 403, timeout, or JSON error.
    Never raises and never blocks the execution funnel.
    """
    v_norm = (venue or "").lower().strip()
    ticker = _normalize_ticker(symbol)

    if v_norm not in US_EQUITY_VENUES:
        return _neutral_state(
            symbol=symbol,
            venue=venue,
            status="NOT_APPLICABLE",
            source="NONE",
            summary=f"Congressional disclosures apply only to US equities ({venue} skipped).",
        )

    cache_key = f"{v_norm}:{ticker}"
    if not force and cache_key in _CACHE:
        ts, payload = _CACHE[cache_key]
        if time.time() - ts < CACHE_TTL_SEC:
            return payload

    try:
        rows, sources = await _fetch_public_s3_rows(force=force)
        if not rows:
            print("Pelosi feed unavailable — skipping optional context")
            return _neutral_state(
                symbol=symbol,
                venue=venue,
                status="UNAVAILABLE_SKIPPED",
                source="PUBLIC_S3",
                summary="Pelosi feed unavailable — skipping optional context.",
            )

        matched = [r for r in rows if r.get("ticker") == ticker]
        matched.sort(key=lambda r: r.get("disclosureDate", ""), reverse=True)
        source_label = "+".join(sources) if sources else "PUBLIC_S3"
        result = _summarize_disclosures(symbol, venue, source_label, matched[:25])
        _CACHE[cache_key] = (time.time(), result)
        return result
    except Exception:
        print("Pelosi feed unavailable — skipping optional context")
        return _neutral_state(
            symbol=symbol,
            venue=venue,
            status="UNAVAILABLE_SKIPPED",
            source="PUBLIC_S3",
            summary="Pelosi feed unavailable — skipping optional context.",
        )
