"""Zero-hardcoding dynamic asset discovery across Crypto, Forex, Metals, US Equities & Indices.

Every ticker is discovered at runtime from public exchange / market-data APIs
(Binance Spot & Futures / CCXT, Twelve Data reference endpoints, Yahoo Finance
screeners & search APIs) and cached locally to JSON for closed-session/offline
continuity. Zero static ticker arrays exist in this module.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
from typing import Any, Dict, List
import urllib.parse
import urllib.request

from config import TWELVEDATA_API_KEY
from runtime.paths import get_cache_dir

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json,text/plain,*/*",
}

# Optional environment overrides (0 = uncapped / full returned board from upstream)
MAX_CRYPTO_SPOT = int(os.environ.get("DYNAMIC_CRYPTO_SPOT_LIMIT", "0") or 0)
MAX_CRYPTO_PERP = int(os.environ.get("DYNAMIC_CRYPTO_PERP_LIMIT", "0") or 0)
MAX_FOREX = int(os.environ.get("DYNAMIC_FOREX_LIMIT", "0") or 0)
MAX_METALS = int(os.environ.get("DYNAMIC_METALS_LIMIT", "0") or 0)
MAX_EQUITIES = int(os.environ.get("DYNAMIC_EQUITY_LIMIT", "0") or 0)
MAX_INDICES = int(os.environ.get("DYNAMIC_INDEX_LIMIT", "0") or 0)

ALLOWED_DISCOVERY_HOSTS = {
    "api.binance.com",
    "fapi.binance.com",
    "api.twelvedata.com",
    "query1.finance.yahoo.com",
    "query2.finance.yahoo.com",
}


def _http_get_json(url: str, timeout: float = 8.0) -> Any:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_DISCOVERY_HOSTS:
        raise ValueError(f"Disallowed discovery host: {parsed.hostname}")
    req = urllib.request.Request(url, headers=BROWSER_HEADERS, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _maybe_slice(items: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    return items[:limit] if limit > 0 else items


def discover_crypto_spot_sync() -> List[Dict[str, Any]]:
    """Query live Binance Spot 24hr tickers via public REST (or CCXT fallback) sorted by quoteVolume."""
    out: List[Dict[str, Any]] = []
    try:
        rows = _http_get_json("https://api.binance.com/api/v3/ticker/24hr", timeout=8.0)
        if isinstance(rows, list):
            usdt = [
                r
                for r in rows
                if isinstance(r, dict)
                and str(r.get("symbol", "")).endswith("USDT")
                and float(r.get("lastPrice") or 0) > 0
                and float(r.get("quoteVolume") or 0) > 0
            ]
            # Sort strictly by live 24h USD quote volume descending
            usdt.sort(key=lambda r: float(r.get("quoteVolume") or 0), reverse=True)
            for r in usdt:
                raw_sym = str(r["symbol"])
                base = raw_sym[:-4]
                if not base or any(sfx in base for sfx in ("UP", "DOWN", "BULL", "BEAR")):
                    continue
                price = float(r["lastPrice"])
                qvol = float(r["quoteVolume"])
                out.append(
                    {
                        "venue": "crypto_spot",
                        "symbol": f"{base}/USDT",
                        "exchangeSymbol": raw_sym,
                        "name": f"{base} / TetherUS",
                        "sector": "Crypto Spot",
                        "source": "CCXT · Binance Spot (Live)",
                        "price": price,
                        "changePct": float(r.get("priceChangePercent") or 0.0),
                        "turnoverUsd": round(qvol, 2),
                        "spreadBps": 1.2 if qvol >= 50_000_000 else 3.5 if qvol >= 5_000_000 else 8.0,
                    }
                )
    except Exception:
        pass

    if not out:
        try:
            import ccxt  # type: ignore

            ex = ccxt.binance({"enableRateLimit": True})
            tickers = ex.fetch_tickers()
            pairs = [
                (sym, t)
                for sym, t in tickers.items()
                if sym.endswith("/USDT") and float(t.get("last") or 0) > 0
            ]
            pairs.sort(key=lambda x: float(x[1].get("quoteVolume") or 0), reverse=True)
            for sym, t in pairs:
                qvol = float(t.get("quoteVolume") or 0)
                out.append(
                    {
                        "venue": "crypto_spot",
                        "symbol": sym,
                        "exchangeSymbol": sym.replace("/", ""),
                        "name": sym,
                        "sector": "Crypto Spot",
                        "source": "CCXT · Binance Spot (Live)",
                        "price": float(t["last"]),
                        "changePct": float(t.get("percentage") or 0.0),
                        "turnoverUsd": round(qvol, 2),
                        "spreadBps": 2.0,
                    }
                )
        except Exception:
            pass

    return _maybe_slice(out, MAX_CRYPTO_SPOT)


def discover_crypto_perp_sync() -> List[Dict[str, Any]]:
    """Query live Binance USD-M Futures perpetual tickers sorted by 24h quoteVolume."""
    out: List[Dict[str, Any]] = []
    try:
        rows = _http_get_json("https://fapi.binance.com/fapi/v1/ticker/24hr", timeout=8.0)
        if isinstance(rows, list):
            usdt = [
                r
                for r in rows
                if isinstance(r, dict)
                and str(r.get("symbol", "")).endswith("USDT")
                and float(r.get("lastPrice") or 0) > 0
                and float(r.get("quoteVolume") or 0) > 0
            ]
            usdt.sort(key=lambda r: float(r.get("quoteVolume") or 0), reverse=True)
            for r in usdt:
                raw_sym = str(r["symbol"])
                base = raw_sym[:-4]
                if not base:
                    continue
                qvol = float(r["quoteVolume"])
                out.append(
                    {
                        "venue": "crypto_perp",
                        "symbol": f"{base}-PERP",
                        "exchangeSymbol": raw_sym,
                        "name": f"{base} Perpetual",
                        "sector": "Crypto Perp",
                        "source": "CCXT · Binance Futures (Live)",
                        "price": float(r["lastPrice"]),
                        "changePct": float(r.get("priceChangePercent") or 0.0),
                        "turnoverUsd": round(qvol, 2),
                        "spreadBps": 1.8 if qvol >= 50_000_000 else 4.2,
                    }
                )
    except Exception:
        pass

    return _maybe_slice(out, MAX_CRYPTO_PERP)


def discover_forex_sync() -> List[Dict[str, Any]]:
    """Discover FX pairs dynamically via Twelve Data /forex_pairs or Yahoo Finance search API."""
    out: List[Dict[str, Any]] = []
    seen: set[str] = set()

    if TWELVEDATA_API_KEY and not TWELVEDATA_API_KEY.startswith("MY_"):
        try:
            payload = _http_get_json(
                f"https://api.twelvedata.com/forex_pairs?currency_quote=USD&apikey={urllib.parse.quote(TWELVEDATA_API_KEY)}",
                timeout=8.0,
            )
            for item in payload.get("data") or []:
                sym = str(item.get("symbol") or "").strip().upper()
                if not sym or "/" not in sym or sym in seen:
                    continue
                seen.add(sym)
                out.append(
                    {
                        "venue": "forex",
                        "symbol": sym,
                        "exchangeSymbol": sym.replace("/", "") + "=X",
                        "name": f"{item.get('currency_base', '')} / {item.get('currency_quote', '')}".strip(" /"),
                        "sector": str(item.get("currency_group") or "FX"),
                        "source": "Twelve Data /forex_pairs",
                        "price": 0.0,
                        "changePct": 0.0,
                        "turnoverUsd": 0.0,
                        "spreadBps": 1.5,
                    }
                )
        except Exception:
            pass

    if not out:
        try:
            payload = _http_get_json(
                "https://query1.finance.yahoo.com/v1/finance/search?q=USD%20currency%20pair&quotesCount=25&newsCount=0",
                timeout=8.0,
            )
            for q in payload.get("quotes") or []:
                if str(q.get("quoteType") or "").upper() != "CURRENCY":
                    continue
                ys = str(q.get("symbol") or "").upper()
                if not ys.endswith("=X"):
                    continue
                pair = ys[:-2]
                sym = f"{pair[:3]}/{pair[3:]}" if len(pair) == 6 else pair
                if sym in seen:
                    continue
                seen.add(sym)
                out.append(
                    {
                        "venue": "forex",
                        "symbol": sym,
                        "exchangeSymbol": ys,
                        "name": str(q.get("shortname") or q.get("longname") or sym),
                        "sector": "FX",
                        "source": "Yahoo Finance Discovery",
                        "price": 0.0,
                        "changePct": 0.0,
                        "turnoverUsd": 0.0,
                        "spreadBps": 1.5,
                    }
                )
        except Exception:
            pass

    return _maybe_slice(out, MAX_FOREX)


def discover_metals_sync() -> List[Dict[str, Any]]:
    """Discover precious metals / commodity instruments dynamically via Twelve Data or Yahoo Finance."""
    out: List[Dict[str, Any]] = []
    seen: set[str] = set()

    if TWELVEDATA_API_KEY and not TWELVEDATA_API_KEY.startswith("MY_"):
        try:
            payload = _http_get_json(
                f"https://api.twelvedata.com/commodities?category=Precious%20Metals&apikey={urllib.parse.quote(TWELVEDATA_API_KEY)}",
                timeout=8.0,
            )
            for item in payload.get("data") or []:
                sym = str(item.get("symbol") or "").strip().upper()
                if not sym or sym in seen:
                    continue
                seen.add(sym)
                out.append(
                    {
                        "venue": "metals",
                        "symbol": sym,
                        "exchangeSymbol": sym,
                        "name": str(item.get("name") or sym),
                        "sector": str(item.get("category") or "Metals"),
                        "source": "Twelve Data /commodities",
                        "price": 0.0,
                        "changePct": 0.0,
                        "turnoverUsd": 0.0,
                        "spreadBps": 2.6,
                    }
                )
        except Exception:
            pass

    if not out:
        for query in ("gold futures", "silver futures", "platinum futures"):
            try:
                payload = _http_get_json(
                    f"https://query1.finance.yahoo.com/v1/finance/search?q={urllib.parse.quote(query)}&quotesCount=6&newsCount=0",
                    timeout=8.0,
                )
                for q in payload.get("quotes") or []:
                    if str(q.get("quoteType") or "").upper() != "FUTURE":
                        continue
                    ys = str(q.get("symbol") or "").upper()
                    if not ys or ys in seen:
                        continue
                    seen.add(ys)
                    out.append(
                        {
                            "venue": "metals",
                            "symbol": ys,
                            "exchangeSymbol": ys,
                            "name": str(q.get("shortname") or q.get("longname") or ys),
                            "sector": "Precious Metals",
                            "source": "Yahoo Finance Discovery",
                            "price": 0.0,
                            "changePct": 0.0,
                            "turnoverUsd": 0.0,
                            "spreadBps": 2.8,
                        }
                    )
            except Exception:
                continue

    return _maybe_slice(out, MAX_METALS)


def discover_us_equities_sync() -> List[Dict[str, Any]]:
    """Discover active US equities dynamically via Yahoo Finance most_actives screener."""
    out: List[Dict[str, Any]] = []
    seen: set[str] = set()
    try:
        payload = _http_get_json(
            "https://query1.finance.yahoo.com/v1/finance/screener/predefined/saved?formatted=false&scrIds=most_actives&count=50",
            timeout=8.0,
        )
        results = ((payload.get("finance") or {}).get("result") or [{}])[0].get("quotes") or []
        for q in results:
            sym = str(q.get("symbol") or "").upper()
            if not sym or sym in seen or "^" in sym:
                continue
            seen.add(sym)
            px = float(q.get("regularMarketPrice") or 0.0)
            vol = float(q.get("regularMarketVolume") or 0.0)
            out.append(
                {
                    "venue": "us_equities",
                    "symbol": sym,
                    "exchangeSymbol": sym,
                    "name": str(q.get("shortName") or q.get("longName") or sym),
                    "sector": str(q.get("sector") or q.get("quoteType") or "US Equity"),
                    "source": "Yahoo Finance Screener (Live)",
                    "price": px,
                    "changePct": float(q.get("regularMarketChangePercent") or 0.0),
                    "turnoverUsd": round(px * vol, 2),
                    "spreadBps": 2.0,
                }
            )
    except Exception:
        pass

    if not out and TWELVEDATA_API_KEY and not TWELVEDATA_API_KEY.startswith("MY_"):
        try:
            payload = _http_get_json(
                f"https://api.twelvedata.com/stocks?exchange=NASDAQ&country=United%20States&apikey={urllib.parse.quote(TWELVEDATA_API_KEY)}",
                timeout=8.0,
            )
            for item in payload.get("data") or []:
                sym = str(item.get("symbol") or "").upper()
                if not sym or sym in seen:
                    continue
                seen.add(sym)
                out.append(
                    {
                        "venue": "us_equities",
                        "symbol": sym,
                        "exchangeSymbol": sym,
                        "name": str(item.get("name") or sym),
                        "sector": str(item.get("type") or "US Equity"),
                        "source": "Twelve Data /stocks",
                        "price": 0.0,
                        "changePct": 0.0,
                        "turnoverUsd": 0.0,
                        "spreadBps": 2.5,
                    }
                )
        except Exception:
            pass

    return _maybe_slice(out, MAX_EQUITIES)


def discover_us_indices_sync() -> List[Dict[str, Any]]:
    """Discover major US index ETFs / indices dynamically via Yahoo Finance search API."""
    out: List[Dict[str, Any]] = []
    seen: set[str] = set()
    try:
        payload = _http_get_json(
            "https://query1.finance.yahoo.com/v1/finance/search?q=index%20etf%20us&quotesCount=15&newsCount=0",
            timeout=8.0,
        )
        for q in payload.get("quotes") or []:
            qt = str(q.get("quoteType") or "").upper()
            if qt not in ("ETF", "INDEX"):
                continue
            sym = str(q.get("symbol") or "").upper()
            if not sym or sym in seen:
                continue
            seen.add(sym)
            out.append(
                {
                    "venue": "us_indices",
                    "symbol": sym,
                    "exchangeSymbol": sym,
                    "name": str(q.get("shortname") or q.get("longname") or sym),
                    "sector": "Index / ETF",
                    "source": "Yahoo Finance Discovery",
                    "price": 0.0,
                    "changePct": 0.0,
                    "turnoverUsd": 0.0,
                    "spreadBps": 1.6,
                }
            )
    except Exception:
        pass

    return _maybe_slice(out, MAX_INDICES)


class DynamicMarketDiscovery:
    """Caches runtime-discovered global instruments to disk with zero hardcoded symbol lists."""

    def __init__(self, cache_path: Path | None = None) -> None:
        self.cache_path = cache_path or (get_cache_dir() / "dynamic_universe.json")
        self._cached: List[Dict[str, Any]] = []
        self._last_refresh_monotonic: float = 0.0
        self._load_cache()

    def _load_cache(self) -> None:
        if not self.cache_path.exists():
            return
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self._cached = data
        except Exception:
            pass

    def _save_cache(self, items: List[Dict[str, Any]]) -> None:
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.cache_path.write_text(json.dumps(items, indent=2), encoding="utf-8")
        except Exception:
            pass

    def get_cached(self) -> List[Dict[str, Any]]:
        return list(self._cached)

    def clear_cache(self) -> None:
        self._cached = []
        self._last_refresh_monotonic = 0.0
        try:
            if self.cache_path.exists():
                self.cache_path.unlink()
        except Exception:
            pass

    def refresh_sync(self, force: bool = False, ttl_seconds: float = 300.0) -> List[Dict[str, Any]]:
        now_m = time.monotonic()
        if not force and self._cached and (now_m - self._last_refresh_monotonic) < ttl_seconds:
            return self.get_cached()

        from concurrent.futures import ThreadPoolExecutor

        tasks = [
            discover_crypto_spot_sync,
            discover_crypto_perp_sync,
            discover_forex_sync,
            discover_metals_sync,
            discover_us_equities_sync,
            discover_us_indices_sync,
        ]
        discovered: List[Dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = [pool.submit(fn) for fn in tasks]
            for fut in futures:
                try:
                    discovered.extend(fut.result(timeout=10.0))
                except Exception:
                    continue

        if discovered:
            now_iso = datetime.now(timezone.utc).isoformat()
            for item in discovered:
                item.setdefault("discoveredAtUtc", now_iso)
            self._cached = discovered
            self._last_refresh_monotonic = now_m
            self._save_cache(discovered)

        return self.get_cached()

    async def refresh(self, force: bool = False, ttl_seconds: float = 300.0) -> List[Dict[str, Any]]:
        return await asyncio.to_thread(self.refresh_sync, force, ttl_seconds)


def select_balanced_universe(
    universe: List[Dict[str, Any]], max_size: int
) -> List[Dict[str, Any]]:
    """Apply max_size cap while keeping full NSE board and balanced representation across ALL asset classes.

    Without balanced allocation, large crypto lists (>700 spot pairs) consume every slot
    after NSE and silently drop crypto_perp, forex, metals, us_equities, and us_indices.
    """
    if max_size <= 0 or len(universe) <= max_size:
        return list(universe)

    nse_items = [u for u in universe if u.get("venue") == "nse_kenya"]
    if len(nse_items) >= max_size:
        return nse_items[:max_size]

    remaining_budget = max_size - len(nse_items)
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for item in universe:
        venue = str(item.get("venue") or "unknown")
        if venue == "nse_kenya":
            continue
        groups.setdefault(venue, []).append(item)

    if not groups:
        return nse_items

    # Water-filling allocation: smallest asset classes (us_indices, metals, us_equities, forex)
    # get full representation up to their fair share; remaining budget splits evenly across
    # larger classes (crypto_spot, crypto_perp).
    quotas: Dict[str, int] = {k: 0 for k in groups}
    active = sorted(groups.keys(), key=lambda k: len(groups[k]))
    budget_left = remaining_budget
    for idx, venue in enumerate(active):
        classes_left = len(active) - idx
        fair_share = budget_left // classes_left
        take = min(len(groups[venue]), fair_share)
        quotas[venue] = take
        budget_left -= take

    # Distribute any remainder slots (from integer floor division) round-robin
    while budget_left > 0:
        progressed = False
        for venue in active:
            if quotas[venue] < len(groups[venue]):
                quotas[venue] += 1
                budget_left -= 1
                progressed = True
                if budget_left == 0:
                    break
        if not progressed:
            break

    selected: List[Dict[str, Any]] = list(nse_items)
    for venue in groups:
        selected.extend(groups[venue][: quotas[venue]])
    return selected


def get_full_dynamic_universe(
    nse_adapter: Any = None,
    discovery: DynamicMarketDiscovery | None = None,
    force_refresh: bool = False,
) -> List[Dict[str, Any]]:
    """Aggregate all asset classes dynamically at runtime without hardcoded ticker arrays."""
    disc = discovery or DynamicMarketDiscovery()
    global_assets = disc.refresh_sync(force=force_refresh) if force_refresh or not disc.get_cached() else disc.get_cached()

    universe: List[Dict[str, Any]] = list(global_assets)

    if nse_adapter is not None:
        for rec in nse_adapter.get_board_records():
            tk = float(rec.get("turnover_kes") or 0.0)
            spread_bps = (
                14.0 if tk >= 10_000_000 else
                24.0 if tk >= 1_000_000 else
                38.0 if tk >= 200_000 else
                58.0 if tk >= 25_000 else
                85.0
            )
            universe.append(
                {
                    "venue": "nse_kenya",
                    "symbol": rec["symbol"],
                    "exchangeSymbol": rec["symbol"],
                    "name": rec.get("company") or rec["symbol"],
                    "sector": rec.get("sector") or "Main Board",
                    "source": rec.get("source") or "NSE Kenya Direct",
                    "price": float(rec.get("price") or 0.0),
                    "changePct": float(rec.get("pct_change") or 0.0),
                    "turnover_kes": tk,
                    "spread_bps": spread_bps,
                }
            )

    return universe
