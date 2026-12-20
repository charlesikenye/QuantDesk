"""Live market data adapters: Direct NSE (nse.co.ke), Twelve Data, Infoway, CCXT, yfinance."""

import asyncio
import csv
from datetime import datetime, timezone
import html as html_lib
import http.cookiejar
import json
from pathlib import Path
import re
import sqlite3
import time
from typing import Dict, List
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

try:
    import httpx
except ImportError:  # pragma: no cover
    httpx = None  # type: ignore[assignment]

try:
    import yfinance as yf
except ImportError:  # pragma: no cover
    yf = None  # type: ignore[assignment]

from config import (
    ALPHAVANTAGE_API_KEY,
    DAILY_QUOTA_LIMITS,
    FIXER_API_KEY,
    INFOWAY_API_KEY,
    RAPIDAPI_FINANCE_KEY,
    TWELVEDATA_API_KEY,
)


class AdapterError(RuntimeError):
    """Explicit upstream adapter failure (surfaces as OFFLINE/INSUFFICIENT)."""


class QuotaPlanner:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def _today(self) -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def can_consume(self, provider: str) -> bool:
        limit = DAILY_QUOTA_LIMITS.get(provider, 100)
        cur = self.conn.execute(
            "SELECT calls_used FROM api_quota WHERE provider = ? AND date_utc = ?",
            (provider, self._today()),
        )
        row = cur.fetchone()
        used = int(row[0]) if row else 0
        return used < limit

    def record(self, provider: str, status: str, error: str | None = None, increment: bool = True) -> None:
        today = self._today()
        limit = DAILY_QUOTA_LIMITS.get(provider, 100)
        now = datetime.now(timezone.utc).isoformat()
        with self.conn:
            self.conn.execute(
                "INSERT OR IGNORE INTO api_quota (provider, date_utc, calls_used, daily_limit) VALUES (?, ?, 0, ?)",
                (provider, today, limit),
            )
            if increment:
                self.conn.execute(
                    "UPDATE api_quota SET calls_used = calls_used + 1, last_call_utc = ?, last_status = ?, last_error = ? WHERE provider = ? AND date_utc = ?",
                    (now, status, error, provider, today),
                )
            else:
                self.conn.execute(
                    "UPDATE api_quota SET last_call_utc = ?, last_status = ?, last_error = ? WHERE provider = ? AND date_utc = ?",
                    (now, status, error, provider, today),
                )


KENYA_HOLIDAYS_MMDD = {
    "01-01",
    "05-01",
    "06-01",
    "10-10",
    "10-20",
    "12-12",
    "12-25",
    "12-26",
}

CORPORATE_STOP_WORDS = {
    "LTD", "LIMITED", "PLC", "ORD", "0RD", "CO", "COMPANY", "THE", "OF", "AND",
    "KENYA", "GROUP", "HOLDINGS", "HOLDING", "CORP", "CORPORATION", "INVESTMENTS",
    "INVESTMENT", "EAST", "AFRICA", "AFRICAN", "EA", "K",
}

NSE_BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://www.nse.co.ke/market-statistics/",
    "Accept": "text/html,application/json,text/csv,*/*;q=0.9",
    "Accept-Language": "en-US,en;q=0.9",
}


def get_nse_session_state(now: datetime | None = None) -> str:
    """Enforce Africa/Nairobi (EAT) trading hours: 09:00 - 15:00 Mon-Fri excluding Kenya holidays."""
    eat_now = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo("Africa/Nairobi"))
    if eat_now.weekday() >= 5:
        return "CLOSED"
    if eat_now.strftime("%m-%d") in KENYA_HOLIDAYS_MMDD:
        return "CLOSED"
    minutes = eat_now.hour * 60 + eat_now.minute
    if 9 * 60 <= minutes < 15 * 60:
        return "OPEN"
    if 15 * 60 <= minutes < 16 * 60:
        return "POST_CLOSE"
    return "CLOSED"


def _strip_tags(raw: str) -> str:
    return html_lib.unescape(re.sub(r"<[^>]+>", "", raw)).strip()


def _derive_ticker_from_company(company: str, isin: str, used: set[str]) -> str:
    """Programmatically derives a ticker symbol when an ISIN is unmapped (no static lists)."""
    cleaned = re.sub(r"O?0?RD\.?\s*[\d.]+", " ", company.upper())
    cleaned = re.sub(r"[^A-Z0-9\s]", " ", cleaned)
    tokens = [t for t in cleaned.split() if t and not t[0].isdigit() and t not in CORPORATE_STOP_WORDS]
    if len(tokens) >= 2:
        cand = "".join(t[0] for t in tokens)[:5]
        if len(cand) < 3:
            cand = (tokens[0][:2] + tokens[1][:2])[:5]
    elif len(tokens) == 1:
        cand = tokens[0][:4]
    else:
        cand = re.sub(r"[^A-Z0-9]", "", isin)[-4:]
    final = cand or isin[-4:]
    suffix = 2
    while final in used:
        final = f"{cand[:3]}{suffix}"
        suffix += 1
    return final


class LiveNSEAdapter:
    """Zero-truncation direct official Nairobi Securities Exchange (nse.co.ke) pipeline."""

    def __init__(self, csv_dir: str | Path | None = None) -> None:
        if csv_dir is not None:
            base = Path(csv_dir)
        elif (Path.cwd() / "nse_csv_drop").exists():
            base = Path.cwd() / "nse_csv_drop"
        elif (Path.cwd().parent / "nse_csv_drop").exists():
            base = Path.cwd().parent / "nse_csv_drop"
        elif len(Path(__file__).resolve().parents) > 3 and (Path(__file__).resolve().parents[3] / "nse_csv_drop").exists():
            base = Path(__file__).resolve().parents[3] / "nse_csv_drop"
        else:
            from runtime.paths import get_writable_data_dir

            base = get_writable_data_dir() / "nse_csv_drop"
        self._base_dir = base.resolve()
        self._cached_board: Dict[str, Dict] = {}
        self._isin_to_ticker: Dict[str, str] = {}
        self._last_fetch_monotonic = 0.0
        self._last_registry_monotonic = 0.0
        self._load_local_registry()
        for rec in self.read_local_csv_drop():
            self._cached_board[rec["symbol"]] = rec

    def _safe_file_path(self, name: str) -> Path:
        safe = Path(name).name
        target = (self._base_dir / safe).resolve()
        if target.parent != self._base_dir:
            raise ValueError("Invalid NSE CSV drop path")
        return target

    def _load_local_registry(self) -> None:
        reg_path = self._safe_file_path("nse_registry.csv")
        if not reg_path.exists():
            return
        with reg_path.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                isin = str(row.get("isin", "")).upper().strip()
                ticker = str(row.get("ticker", "")).upper().strip()
                if isin and ticker:
                    self._isin_to_ticker[isin] = ticker

    def _write_local_registry(self) -> None:
        if not self._isin_to_ticker:
            return
        reg_path = self._safe_file_path("nse_registry.csv")
        reg_path.parent.mkdir(parents=True, exist_ok=True)
        with reg_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["isin", "ticker"])
            for isin, ticker in self._isin_to_ticker.items():
                writer.writerow([isin, ticker])

    def write_local_csv_drop(self, records: List[Dict]) -> None:
        if not records:
            return
        csv_path = self._safe_file_path("nse_main_board.csv")
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = [
            "ticker", "symbol", "isin", "company", "sector",
            "price", "pct_change", "volume", "turnover_kes", "source", "timestamp_utc",
        ]
        with csv_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in records:
                writer.writerow({k: r.get(k, "") for k in fieldnames})

    def read_local_csv_drop(self) -> List[Dict]:
        csv_path = self._safe_file_path("nse_main_board.csv")
        if not csv_path.exists():
            return []
        out: List[Dict] = []
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    price = float(row.get("price") or 0)
                except ValueError:
                    continue
                if price <= 0:
                    continue
                ticker = str(row.get("ticker", "")).upper()
                symbol = str(row.get("symbol", "")).upper() or f"{ticker}.NR"
                volume = max(0.0, float(row.get("volume") or 0))
                turnover = float(row.get("turnover_kes") or (price * volume))
                out.append({
                    "ticker": ticker,
                    "symbol": symbol,
                    "isin": str(row.get("isin", "")).upper(),
                    "company": str(row.get("company", "") or ticker),
                    "sector": str(row.get("sector", "") or "Main Board"),
                    "price": price,
                    "pct_change": float(row.get("pct_change") or 0),
                    "volume": volume,
                    "turnover_kes": round(turnover, 2),
                    "source": "NSE CSV Drop (EOD)",
                    "timestamp_utc": str(row.get("timestamp_utc") or datetime.now(timezone.utc).isoformat()),
                })
        return out

    def get_board_records(self) -> List[Dict]:
        return list(self._cached_board.values())

    def _ensure_registry_sync(self) -> None:
        now_m = time.monotonic()
        if len(self._isin_to_ticker) >= 50 and (now_m - self._last_registry_monotonic) < 86400.0:
            return
        try:
            req = urllib.request.Request(
                "https://www.nse.co.ke/listed-companies/",
                headers=NSE_BROWSER_HEADERS,
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = resp.read().decode("utf-8", errors="replace")
            matches = re.findall(
                r"Trading\s*Symbol:\s*([A-Z0-9.\-]+)[\s\S]{0,220}?ISIN\s*CODE:\s*([A-Z0-9]+)",
                body,
                flags=re.IGNORECASE,
            )
            for t, i in matches:
                isin = re.sub(r"[^A-Z0-9]", "", i.upper())
                ticker = re.sub(r"[^A-Z0-9.\-]", "", t.upper())
                if isin and ticker and isin not in self._isin_to_ticker:
                    self._isin_to_ticker[isin] = ticker
            if self._isin_to_ticker:
                self._last_registry_monotonic = now_m
                self._write_local_registry()
        except Exception:
            pass

    def _fetch_full_board_ajax_sync(self) -> List[Dict]:
        from concurrent.futures import ThreadPoolExecutor

        self._ensure_registry_sync()
        jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

        stats_req = urllib.request.Request(
            "https://www.nse.co.ke/dataservices/market-statistics/",
            headers=NSE_BROWSER_HEADERS,
            method="GET",
        )
        with opener.open(stats_req, timeout=10) as resp:
            html_body = resp.read().decode("utf-8", errors="replace")

        m = re.search(r"var\s+wp_ajax\s*=\s*(\{[^}]+\})", html_body)
        if not m:
            raise AdapterError("NSE wp_ajax nonce missing from market-statistics page")
        cfg = json.loads(m.group(1))
        ajax_url = str(cfg.get("ajaxurl") or "https://www.nse.co.ke/dataservices/wp-admin/admin-ajax.php")
        if not ajax_url.startswith("https://www.nse.co.ke/"):
            ajax_url = "https://www.nse.co.ke/dataservices/wp-admin/admin-ajax.php"
        nonce = str(cfg.get("ajaxnonce") or "")

        sel = re.search(r'<select[^>]*id=["\']filtersectors["\'][^>]*>([\s\S]*?)</select>', html_body, flags=re.IGNORECASE)
        sectors: List[tuple[str, str]] = []
        if sel:
            for val, lbl in re.findall(r'<option[^>]*value=["\']([^"\']*)["\'][^>]*>([^<]*)</option>', sel.group(1), flags=re.IGNORECASE):
                v = val.strip()
                if v:
                    sectors.append((v, _strip_tags(lbl) or v.upper()))
        if not sectors:
            raise AdapterError("No dynamic sector options found on NSE statistics page")

        def _fetch_sector(item: tuple[str, str]) -> tuple[str, str]:
            sec_val, sec_label = item
            try:
                form = urllib.parse.urlencode(
                    {"action": "display_prices", "security": nonce, "sector": sec_val}
                ).encode("utf-8")
                post_headers = {
                    **NSE_BROWSER_HEADERS,
                    "Referer": "https://www.nse.co.ke/dataservices/market-statistics/",
                    "X-Requested-With": "XMLHttpRequest",
                    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                }
                req = urllib.request.Request(ajax_url, data=form, headers=post_headers, method="POST")
                with opener.open(req, timeout=10) as resp:
                    return sec_label, resp.read().decode("utf-8", errors="replace")
            except Exception:
                return sec_label, ""

        with ThreadPoolExecutor(max_workers=6) as pool:
            fragments = list(pool.map(_fetch_sector, sectors))

        now_iso = datetime.now(timezone.utc).isoformat()
        seen_isins: set[str] = set()
        used_tickers: set[str] = set(self._isin_to_ticker.values())
        records: List[Dict] = []

        for sec_label, frag in fragments:
            if not frag:
                continue
            cleaned = re.sub(r"<style>[\s\S]*?</style>", "", frag, flags=re.IGNORECASE)
            for row_html in re.findall(r"<tr[^>]*>[\s\S]*?</tr>", cleaned, flags=re.IGNORECASE):
                cells = [_strip_tags(c) for c in re.findall(r"<t[hd][^>]*>[\s\S]*?</t[hd]>", row_html, flags=re.IGNORECASE)]
                if len(cells) < 5:
                    continue
                company, isin_raw, vol_str, price_str, pct_str = cells[:5]
                isin = re.sub(r"[^A-Z0-9]", "", isin_raw.upper())
                if not company or company.lower() == "company" or "isin" in isin.lower() or not isin:
                    continue
                if isin in seen_isins:
                    continue
                try:
                    price = float(price_str.replace(",", ""))
                except ValueError:
                    continue
                if price <= 0:
                    continue
                try:
                    volume = max(0.0, float(vol_str.replace(",", "") or 0))
                except ValueError:
                    volume = 0.0
                try:
                    pct_change = float(pct_str.replace("%", "").replace(",", "").strip() or 0)
                except ValueError:
                    pct_change = 0.0

                ticker = self._isin_to_ticker.get(isin)
                if not ticker:
                    ticker = _derive_ticker_from_company(company, isin, used_tickers)
                    self._isin_to_ticker[isin] = ticker
                used_tickers.add(ticker)
                seen_isins.add(isin)

                records.append({
                    "ticker": ticker,
                    "symbol": f"{ticker}.NR",
                    "isin": isin,
                    "company": company,
                    "sector": sec_label,
                    "price": price,
                    "pct_change": pct_change,
                    "volume": volume,
                    "turnover_kes": round(price * volume, 2),
                    "source": "NSE Kenya Direct (Live)",
                    "timestamp_utc": now_iso,
                })

        if records:
            self._write_local_registry()
        return records

    def sync_full_board_sync(
        self,
        session_state: str | None = None,
        force_refresh: bool = False,
        planner: QuotaPlanner | None = None,
    ) -> List[Dict]:
        sess = session_state or get_nse_session_state()
        now_m = time.monotonic()

        # Session-Aware Ingestion: HALT live polling during CLOSED/POST_CLOSE hours
        if sess != "OPEN":
            if not self._cached_board:
                csv_records = self.read_local_csv_drop()
                if csv_records:
                    self._cached_board = {r["symbol"]: r for r in csv_records}
                    self._last_fetch_monotonic = now_m
                    return self.get_board_records()
            else:
                return self.get_board_records()

        if not force_refresh and (now_m - self._last_fetch_monotonic) < 60.0 and len(self._cached_board) >= 40:
            return self.get_board_records()

        records: List[Dict] = []
        try:
            records = self._fetch_full_board_ajax_sync()
            if records:
                self._cached_board = {}
                for r in records:
                    r_copy = dict(r)
                    if sess != "OPEN":
                        r_copy["source"] = "NSE Kenya Direct (EOD)"
                    self._cached_board[r_copy["symbol"]] = r_copy
                self._last_fetch_monotonic = now_m
                self.write_local_csv_drop(list(self._cached_board.values()))
                if planner:
                    planner.record("nse_direct", "OK", None, increment=True)
        except Exception as exc:
            if planner:
                planner.record("nse_direct", "ERROR", str(exc), increment=True)

        if not records:
            csv_records = self.read_local_csv_drop()
            if csv_records:
                self._cached_board = {r["symbol"]: r for r in csv_records}
                self._last_fetch_monotonic = now_m

        return self.get_board_records()

    async def sync_full_board(
        self,
        session_state: str | None = None,
        force_refresh: bool = False,
        planner: QuotaPlanner | None = None,
    ) -> List[Dict]:
        return await asyncio.to_thread(
            self.sync_full_board_sync, session_state, force_refresh, planner
        )

    def to_bar(self, rec: Dict, session_state: str) -> Dict:
        pct = float(rec.get("pct_change") or 0.0)
        price = float(rec["price"])
        prev_close = price / (1.0 + pct / 100.0) if pct != -100.0 else price
        dec = 4 if price < 10 else 2
        o = round(prev_close, dec)
        c = round(price, dec)
        src = str(rec.get("source", "NSE Kenya Direct (EOD)"))
        if session_state != "OPEN" and "CSV" not in src:
            src = "NSE Kenya Direct (EOD)"
        return {
            "timestamp_utc": rec["timestamp_utc"],
            "open": o,
            "high": max(o, c),
            "low": min(o, c),
            "close": c,
            "volume": float(rec.get("volume") or 0.0),
            "source": src,
        }

    def fetch_symbol_bars_sync(
        self,
        symbol: str,
        session_state: str | None = None,
        force_refresh: bool = False,
        planner: QuotaPlanner | None = None,
    ) -> List[Dict]:
        sess = session_state or get_nse_session_state()
        self.sync_full_board_sync(sess, force_refresh, planner)
        upper = symbol.upper()
        picked = self._cached_board.get(upper) or self._cached_board.get(
            upper if upper.endswith(".NR") else f"{upper}.NR"
        )
        return [self.to_bar(picked, sess)] if picked else []

    async def fetch_symbol_bars(
        self,
        symbol: str,
        session_state: str | None = None,
        force_refresh: bool = False,
        planner: QuotaPlanner | None = None,
    ) -> List[Dict]:
        return await asyncio.to_thread(
            self.fetch_symbol_bars_sync, symbol, session_state, force_refresh, planner
        )


async def fetch_twelvedata(symbol: str, interval: str = "15min", planner: QuotaPlanner | None = None) -> List[Dict]:
    if not TWELVEDATA_API_KEY:
        raise AdapterError("TWELVEDATA_API_KEY not configured")
    if planner and not planner.can_consume("twelvedata"):
        raise AdapterError("Twelve Data daily quota exhausted")
    url = (
        f"https://api.twelvedata.com/time_series?symbol={symbol}"
        f"&interval={interval}&outputsize=80&apikey={TWELVEDATA_API_KEY}"
    )
    async with httpx.AsyncClient(timeout=4.0) as client:
        resp = await client.get(url)
        payload = resp.json()
        if resp.status_code != 200 or payload.get("status") == "error":
            msg = payload.get("message", f"HTTP {resp.status_code}")
            if planner:
                planner.record("twelvedata", "ERROR", msg, increment=True)
            raise AdapterError(f"Twelve Data: {msg}")
        if planner:
            planner.record("twelvedata", "OK", None, increment=True)
        return [
            {
                "timestamp_utc": v["datetime"],
                "open": float(v["open"]),
                "high": float(v["high"]),
                "low": float(v["low"]),
                "close": float(v["close"]),
                "volume": float(v.get("volume") or 1000.0),
            }
            for v in reversed(payload.get("values", []))
        ]


async def fetch_infoway_kline(code: str, kind: str = "common", kline_type: int = 4) -> List[Dict]:
    if not INFOWAY_API_KEY:
        raise AdapterError("INFOWAY_API_KEY not configured")
    url = f"https://data.infoway.io/{kind}/v2/batch_kline"
    async with httpx.AsyncClient(timeout=4.0) as client:
        resp = await client.post(
            url,
            headers={"apiKey": INFOWAY_API_KEY, "Content-Type": "application/json"},
            json={"klineType": kline_type, "klineNum": 60, "codes": code},
        )
        data = resp.json()
        if resp.status_code != 200 or data.get("ret") != 200:
            raise AdapterError(data.get("msg", f"Infoway HTTP {resp.status_code}"))
        bars = (data.get("data") or [{}])[0].get("respList", [])
        return [
            {
                "timestamp_utc": datetime.fromtimestamp(int(b["t"]), tz=timezone.utc).isoformat(),
                "open": float(b["o"]),
                "high": float(b["h"]),
                "low": float(b["l"]),
                "close": float(b["c"]),
                "volume": float(b["v"]),
            }
            for b in bars
        ]


def fetch_yfinance_equity(symbol: str, interval: str = "15m", period: str = "5d") -> List[Dict]:
    df = yf.download(symbol, period=period, interval=interval, auto_adjust=True, progress=False)
    if df.empty:
        raise AdapterError(f"yfinance returned no rows for {symbol}")
    rows = []
    for idx, r in df.iterrows():
        rows.append({
            "timestamp_utc": idx.to_pydatetime().astimezone(timezone.utc).isoformat(),
            "open": float(r["Open"]),
            "high": float(r["High"]),
            "low": float(r["Low"]),
            "close": float(r["Close"]),
            "volume": float(r["Volume"]),
        })
    return rows


async def fetch_binance_candles(symbol: str, interval: str = "15m", limit: int = 80) -> List[Dict]:
    url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval={interval}&limit={limit}"
    async with httpx.AsyncClient(timeout=3.0) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        rows = resp.json()
        return [
            {
                "timestamp_utc": r[0],
                "open": float(r[1]),
                "high": float(r[2]),
                "low": float(r[3]),
                "close": float(r[4]),
                "volume": float(r[5]),
            }
            for r in rows
        ]


async def fetch_rapidapi_yf166(
    symbol: str, interval: str = "15m", range_str: str = "5d", planner: QuotaPlanner | None = None
) -> List[Dict]:
    if not RAPIDAPI_FINANCE_KEY:
        raise AdapterError("RAPIDAPI_FINANCE_KEY not configured")
    host = "yahoo-finance166.p.rapidapi.com"
    url = f"https://{host}/api/stock/get-chart?region=US&range={range_str}&symbol={symbol}&interval={interval}"
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.get(
            url, headers={"x-rapidapi-key": RAPIDAPI_FINANCE_KEY, "x-rapidapi-host": host}
        )
        if resp.status_code != 200:
            if planner:
                planner.record("rapidapi_finance", "ERROR", f"YF166 HTTP {resp.status_code}", increment=True)
            raise AdapterError(f"RapidAPI YF166 HTTP {resp.status_code}")
        data = resp.json()
        result = (data.get("chart") or {}).get("result", [None])[0]
        if not result:
            raise AdapterError(f"RapidAPI YF166 empty result for {symbol}")
        ts = result.get("timestamp", [])
        quote = (result.get("indicators") or {}).get("quote", [{}])[0]
        out: List[Dict] = []
        for i in range(max(0, len(ts) - 80), len(ts)):
            o = (quote.get("open") or [])[i]
            h = (quote.get("high") or [])[i]
            l = (quote.get("low") or [])[i]
            c = (quote.get("close") or [])[i]
            v = (quote.get("volume") or [0])[i] or 0
            if None in (o, h, l, c):
                continue
            out.append({
                "timestamp_utc": datetime.fromtimestamp(int(ts[i]), tz=timezone.utc).isoformat(),
                "open": float(o),
                "high": float(h),
                "low": float(l),
                "close": float(c),
                "volume": float(v),
            })
        if planner and out:
            planner.record("rapidapi_finance", "OK", None, increment=True)
        return out


async def fetch_rapidapi_yf15(
    symbol: str, interval: str = "15m", planner: QuotaPlanner | None = None
) -> List[Dict]:
    if not RAPIDAPI_FINANCE_KEY:
        raise AdapterError("RAPIDAPI_FINANCE_KEY not configured")
    host = "yahoo-finance15.p.rapidapi.com"
    url = f"https://{host}/api/v1/markets/stock/history?symbol={symbol}&interval={interval}&diffandsplits=false"
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.get(
            url, headers={"x-rapidapi-key": RAPIDAPI_FINANCE_KEY, "x-rapidapi-host": host}
        )
        if resp.status_code != 200:
            raise AdapterError(f"RapidAPI YF15 HTTP {resp.status_code}")
        body = (resp.json() or {}).get("body")
        if not isinstance(body, dict):
            raise AdapterError(f"RapidAPI YF15 invalid body for {symbol}")
        items = sorted(
            [v for v in body.values() if isinstance(v, dict) and v.get("date_utc") and v.get("close")],
            key=lambda x: int(x["date_utc"]),
        )[-80:]
        if planner and items:
            planner.record("rapidapi_finance", "OK", None, increment=True)
        return [
            {
                "timestamp_utc": datetime.fromtimestamp(int(b["date_utc"]), tz=timezone.utc).isoformat(),
                "open": float(b.get("open") or b["close"]),
                "high": float(b.get("high") or b["close"]),
                "low": float(b.get("low") or b["close"]),
                "close": float(b["close"]),
                "volume": float(b.get("volume") or 0),
            }
            for b in items
        ]


async def fetch_rapidapi_rtfd_fx(
    from_symbol: str, to_symbol: str, period: str = "1D", planner: QuotaPlanner | None = None
) -> List[Dict]:
    if not RAPIDAPI_FINANCE_KEY:
        raise AdapterError("RAPIDAPI_FINANCE_KEY not configured")
    host = "real-time-finance-data.p.rapidapi.com"
    url = (
        f"https://{host}/currency-time-series?from_symbol={from_symbol}"
        f"&to_symbol={to_symbol}&period={period}&language=en"
    )
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.get(
            url, headers={"x-rapidapi-key": RAPIDAPI_FINANCE_KEY, "x-rapidapi-host": host}
        )
        if resp.status_code != 200:
            raise AdapterError(f"RapidAPI RTFD HTTP {resp.status_code}")
        ts = ((resp.json() or {}).get("data") or {}).get("time_series") or {}
        if planner and ts:
            planner.record("rapidapi_finance", "OK", None, increment=True)
        out: List[Dict] = []
        for dt_str, pt in list(ts.items())[-80:]:
            px = float(pt.get("exchange_rate") or pt.get("price") or 0)
            if px <= 0:
                continue
            out.append({
                "timestamp_utc": dt_str,
                "open": px,
                "high": px,
                "low": px,
                "close": px,
                "volume": 0.0,
            })
        return out


def compute_fixer_pair_rate(rates: Dict[str, float], base: str, quote: str) -> float | None:
    """Compute cross rate BASE/QUOTE from a Fixer EUR-based rates map."""
    b = base.upper().strip()
    q = quote.upper().strip()
    if not b or not q:
        return None
    if b == q:
        return 1.0
    r_base = 1.0 if b == "EUR" else rates.get(b)
    r_quote = 1.0 if q == "EUR" else rates.get(q)
    if not r_base or not r_quote or r_base <= 0 or r_quote <= 0:
        return None
    return round(float(r_quote) / float(r_base), 6)


async def fetch_alphavantage_daily(
    symbol: str, planner: QuotaPlanner | None = None
) -> List[Dict]:
    """Primary US Equities/Indices and secondary FX/Metals daily OHLCV via Alpha Vantage TIME_SERIES_DAILY."""
    if not ALPHAVANTAGE_API_KEY or ALPHAVANTAGE_API_KEY.startswith("MY_"):
        raise AdapterError("ALPHAVANTAGE_API_KEY not configured")
    if planner and not planner.can_consume("alphavantage"):
        planner.record("alphavantage", "SKIPPED_QUOTA", "Daily Alpha Vantage limit reached", increment=False)
        raise AdapterError("Alpha Vantage daily quota reached")

    url = (
        "https://www.alphavantage.co/query?function=TIME_SERIES_DAILY"
        f"&symbol={urllib.parse.quote(symbol)}&outputsize=compact&apikey={urllib.parse.quote(ALPHAVANTAGE_API_KEY)}"
    )
    try:
        if httpx is not None:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url)
                if resp.status_code != 200:
                    if planner:
                        planner.record("alphavantage", "ERROR", f"HTTP {resp.status_code}", increment=True)
                    raise AdapterError(f"Alpha Vantage HTTP {resp.status_code}")
                data = resp.json()
        else:
            req = urllib.request.Request(url, headers=NSE_BROWSER_HEADERS)
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except AdapterError:
        raise
    except Exception as exc:
        if planner:
            planner.record("alphavantage", "ERROR", str(exc), increment=True)
        raise AdapterError(f"Alpha Vantage error: {exc}") from exc

    note = data.get("Note") or data.get("Information") or data.get("Error Message")
    ts = data.get("Time Series (Daily)")
    if not isinstance(ts, dict) or not ts:
        if planner:
            planner.record("alphavantage", "ERROR", str(note or "Empty time series"), increment=True)
        raise AdapterError(f"Alpha Vantage empty daily series for {symbol}: {note}")

    out: List[Dict] = []
    for dt_str in sorted(ts.keys())[-80:]:
        pt = ts[dt_str]
        try:
            out.append({
                "timestamp_utc": f"{dt_str}T21:00:00+00:00",
                "open": float(pt["1. open"]),
                "high": float(pt["2. high"]),
                "low": float(pt["3. low"]),
                "close": float(pt["4. close"]),
                "volume": float(pt.get("5. volume", 0.0)),
                "source": "Alpha Vantage (Daily)",
            })
        except (KeyError, ValueError, TypeError):
            continue

    if planner:
        planner.record("alphavantage", "OK" if out else "ERROR", None, increment=True)
    return out


async def fetch_alphavantage_global_quote(
    symbol: str, planner: QuotaPlanner | None = None
) -> Dict:
    """Real-time / last-close quote via Alpha Vantage GLOBAL_QUOTE."""
    if not ALPHAVANTAGE_API_KEY or ALPHAVANTAGE_API_KEY.startswith("MY_"):
        raise AdapterError("ALPHAVANTAGE_API_KEY not configured")
    if planner and not planner.can_consume("alphavantage"):
        planner.record("alphavantage", "SKIPPED_QUOTA", "Daily Alpha Vantage limit reached", increment=False)
        raise AdapterError("Alpha Vantage daily quota reached")

    url = (
        "https://www.alphavantage.co/query?function=GLOBAL_QUOTE"
        f"&symbol={urllib.parse.quote(symbol)}&apikey={urllib.parse.quote(ALPHAVANTAGE_API_KEY)}"
    )
    try:
        if httpx is not None:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url)
                if resp.status_code != 200:
                    if planner:
                        planner.record("alphavantage", "ERROR", f"HTTP {resp.status_code}", increment=True)
                    raise AdapterError(f"Alpha Vantage GLOBAL_QUOTE HTTP {resp.status_code}")
                data = resp.json()
        else:
            req = urllib.request.Request(url, headers=NSE_BROWSER_HEADERS)
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except AdapterError:
        raise
    except Exception as exc:
        if planner:
            planner.record("alphavantage", "ERROR", str(exc), increment=True)
        raise AdapterError(f"Alpha Vantage GLOBAL_QUOTE error: {exc}") from exc

    q = data.get("Global Quote") or {}
    price = float(q.get("05. price") or 0.0)
    if price <= 0:
        note = data.get("Note") or data.get("Information") or data.get("Error Message") or "Empty quote"
        if planner:
            planner.record("alphavantage", "ERROR", str(note), increment=True)
        raise AdapterError(f"Alpha Vantage empty quote for {symbol}: {note}")

    pct_raw = str(q.get("10. change percent") or "0").replace("%", "").strip()
    if planner:
        planner.record("alphavantage", "OK", None, increment=True)
    return {
        "symbol": str(q.get("01. symbol") or symbol).upper(),
        "open": float(q.get("02. open") or price),
        "high": float(q.get("03. high") or price),
        "low": float(q.get("04. low") or price),
        "price": price,
        "volume": float(q.get("06. volume") or 0.0),
        "pctChange": float(pct_raw or 0.0),
        "latestTradingDay": str(q.get("07. latest trading day") or ""),
        "source": "Alpha Vantage GLOBAL_QUOTE",
    }


async def fetch_fixer_latest_rates(
    symbols: List[str] | None = None, planner: QuotaPlanner | None = None
) -> Dict[str, float]:
    """Primary real-time Forex rate batch via Fixer.io /latest (EUR-base cross-rate safe)."""
    if not FIXER_API_KEY or FIXER_API_KEY.startswith("MY_"):
        raise AdapterError("FIXER_API_KEY not configured")
    if planner and not planner.can_consume("fixer"):
        planner.record("fixer", "SKIPPED_QUOTA", "Daily Fixer.io limit reached", increment=False)
        raise AdapterError("Fixer.io daily quota reached")

    params = {"access_key": FIXER_API_KEY}
    if symbols:
        params["symbols"] = ",".join(sorted({s.upper().strip() for s in symbols if s.strip()}))
    url = f"https://data.fixer.io/api/latest?{urllib.parse.urlencode(params)}"
    try:
        if httpx is not None:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url)
                if resp.status_code != 200:
                    if planner:
                        planner.record("fixer", "ERROR", f"HTTP {resp.status_code}", increment=True)
                    raise AdapterError(f"Fixer.io HTTP {resp.status_code}")
                data = resp.json()
        else:
            req = urllib.request.Request(url, headers=NSE_BROWSER_HEADERS)
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except AdapterError:
        raise
    except Exception as exc:
        if planner:
            planner.record("fixer", "ERROR", str(exc), increment=True)
        raise AdapterError(f"Fixer.io error: {exc}") from exc

    if not data.get("success") or not isinstance(data.get("rates"), dict):
        err = (data.get("error") or {}).get("info") or "Fixer.io returned success=false"
        if planner:
            planner.record("fixer", "ERROR", str(err), increment=True)
        raise AdapterError(str(err))

    rates = {str(k).upper(): float(v) for k, v in data["rates"].items() if float(v or 0) > 0}
    rates.setdefault("EUR", 1.0)
    if planner:
        planner.record("fixer", "OK", None, increment=True)
    return rates


from data.discovery import (  # noqa: E402,F401
    DynamicMarketDiscovery,
    get_full_dynamic_universe,
    select_balanced_universe,
)

