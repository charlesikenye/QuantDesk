"""Flexible Broker Router: PaperBroker coexists cleanly with Alpaca -> CCXT live failover."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
import os
import uuid
import httpx

from config import (
    ALPACA_API_KEY,
    ALPACA_API_SECRET,
    ALPACA_BASE_URL,
    CCXT_API_KEY,
    CCXT_API_SECRET,
    CCXT_EXCHANGE,
    CCXT_PASSWORD,
    CCXT_SANDBOX,
    EXECUTION_MODE,
)


@dataclass
class FillResult:
    order_id: str
    symbol: str
    side: str
    qty: float
    fill_price: float
    fee_usd: float
    timestamp_utc: str
    broker_provider: str


def get_execution_mode() -> str:
    return EXECUTION_MODE


def _resolve_alpaca_config() -> tuple[str, str, str]:
    key = (
        os.environ.get("ALPACA_API_KEY", "").strip()
        or os.environ.get("APACA_API_KEY", "").strip()
        or ALPACA_API_KEY.strip()
    )
    sec = (
        os.environ.get("ALPACA_API_SECRET", "").strip()
        or os.environ.get("APACA_API_SECRET", "").strip()
        or ALPACA_API_SECRET.strip()
    )
    raw_base = (
        os.environ.get("ALPACA_BASE_URL", "").strip()
        or os.environ.get("APACA_API_ENDPOINT", "").strip()
        or ALPACA_BASE_URL.strip()
        or "https://paper-api.alpaca.markets"
    )
    base_url = raw_base.rstrip("/")
    if base_url.lower().endswith("/v2"):
        base_url = base_url[:-3]
    return key, sec, base_url


def _has_alpaca_keys() -> bool:
    key, sec, _ = _resolve_alpaca_config()
    return bool(key and sec and not key.startswith("MY_") and not sec.startswith("MY_"))


def _has_ccxt_keys() -> bool:
    key = os.environ.get("CCXT_API_KEY", CCXT_API_KEY).strip()
    sec = os.environ.get("CCXT_API_SECRET", CCXT_API_SECRET).strip()
    return bool(key and sec and not key.startswith("MY_") and not sec.startswith("MY_"))


def is_live_broker_configured() -> bool:
    return _has_alpaca_keys() or _has_ccxt_keys()


def get_active_broker_provider(mode: str = "PAPER") -> str:
    if mode.upper() == "PAPER":
        return "PaperBroker"
    if _has_alpaca_keys():
        return "Alpaca REST v2 (Primary)"
    if _has_ccxt_keys():
        ex = os.environ.get("CCXT_EXCHANGE", CCXT_EXCHANGE).strip().lower() or "binance"
        return f"CCXT ({ex})"
    return "PaperBroker (No Live Keys)"


class PaperBroker:
    def __init__(self, slippage_bps: float = 1.5, fee_bps: float = 4.0) -> None:
        self.slippage_bps = slippage_bps
        self.fee_bps = fee_bps

    def execute_market_order(
        self, symbol: str, side: str, qty: float, bid: float, ask: float
    ) -> FillResult:
        base = ask if side == "LONG" else bid
        slip = base * (self.slippage_bps / 10_000.0)
        fill_price = base + slip if side == "LONG" else base - slip
        fee_usd = fill_price * qty * (self.fee_bps / 10_000.0)
        return FillResult(
            order_id=f"PPR-{uuid.uuid4().hex[:8].upper()}",
            symbol=symbol,
            side=side,
            qty=qty,
            fill_price=round(fill_price, 6),
            fee_usd=round(fee_usd, 6),
            timestamp_utc=datetime.now(timezone.utc).isoformat(),
            broker_provider="PaperBroker",
        )


class LiveBrokerBase(ABC):
    provider_name: str = "Unknown"

    @abstractmethod
    async def execute_market_order(
        self, symbol: str, side: str, qty: float, bid: float, ask: float
    ) -> FillResult:
        raise NotImplementedError

    @abstractmethod
    async def verify_connection(self) -> None:
        raise NotImplementedError


class LiveAlpacaBroker(LiveBrokerBase):
    provider_name = "Alpaca REST v2"

    def _creds(self) -> tuple[str, str, str]:
        key, sec, base_url = _resolve_alpaca_config()
        if not key or not sec or key.startswith("MY_") or sec.startswith("MY_"):
            raise RuntimeError("ALPACA_API_KEY / ALPACA_API_SECRET missing.")
        return key, sec, base_url

    async def verify_connection(self) -> None:
        key, sec, base_url = self._creds()
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(
                f"{base_url}/v2/account",
                headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": sec},
            )
            if resp.status_code >= 300:
                raise RuntimeError(f"Alpaca account check failed ({resp.status_code}): {resp.text[:160]}")

    async def execute_market_order(
        self, symbol: str, side: str, qty: float, bid: float, ask: float
    ) -> FillResult:
        key, sec, base_url = self._creds()
        alpaca_symbol = symbol.replace("-PERP", "/USD")
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                f"{base_url}/v2/orders",
                headers={
                    "APCA-API-KEY-ID": key,
                    "APCA-API-SECRET-KEY": sec,
                    "Content-Type": "application/json",
                },
                json={
                    "symbol": alpaca_symbol,
                    "qty": str(qty),
                    "side": "buy" if side == "LONG" else "sell",
                    "type": "market",
                    "time_in_force": "gtc",
                },
            )
            if resp.status_code >= 300:
                raise RuntimeError(f"Alpaca live order rejected ({resp.status_code}): {resp.text[:180]}")
            data = resp.json()
            fill_px = float(data.get("filled_avg_price") or (ask if side == "LONG" else bid))
            return FillResult(
                order_id=str(data.get("id", f"ALP-{uuid.uuid4().hex[:8].upper()}")),
                symbol=symbol,
                side=side,
                qty=qty,
                fill_price=round(fill_px, 6),
                fee_usd=0.0,
                timestamp_utc=datetime.now(timezone.utc).isoformat(),
                broker_provider=self.provider_name,
            )


class CcxtLiveBroker(LiveBrokerBase):
    """CCXT exchange adapter supporting Binance and alternative live exchanges."""

    def __init__(self, exchange_id: str | None = None) -> None:
        self.exchange_id = (
            exchange_id or os.environ.get("CCXT_EXCHANGE", CCXT_EXCHANGE) or "binance"
        ).strip().lower()
        self.provider_name = f"CCXT ({self.exchange_id})"

    def _build_client(self):
        import ccxt.async_support as ccxt_async  # type: ignore

        key = os.environ.get("CCXT_API_KEY", CCXT_API_KEY).strip()
        sec = os.environ.get("CCXT_API_SECRET", CCXT_API_SECRET).strip()
        password = os.environ.get("CCXT_PASSWORD", CCXT_PASSWORD).strip()
        if not key or not sec or key.startswith("MY_") or sec.startswith("MY_"):
            raise RuntimeError(f"CCXT_API_KEY / CCXT_API_SECRET missing for {self.exchange_id}.")
        if not hasattr(ccxt_async, self.exchange_id):
            raise RuntimeError(f"Unknown CCXT exchange '{self.exchange_id}'.")
        cls = getattr(ccxt_async, self.exchange_id)
        params = {"apiKey": key, "secret": sec, "enableRateLimit": True}
        if password:
            params["password"] = password
        client = cls(params)
        if os.environ.get("CCXT_SANDBOX", str(CCXT_SANDBOX)).lower() in ("1", "true", "yes"):
            client.set_sandbox_mode(True)
        return client

    async def verify_connection(self) -> None:
        client = self._build_client()
        try:
            await client.fetch_balance()
        finally:
            await client.close()

    async def execute_market_order(
        self, symbol: str, side: str, qty: float, bid: float, ask: float
    ) -> FillResult:
        client = self._build_client()
        ccxt_symbol = symbol.replace("-PERP", "/USDT")
        ccxt_side = "buy" if side == "LONG" else "sell"
        try:
            order = await client.create_market_order(ccxt_symbol, ccxt_side, qty)
            fill_px = float(order.get("average") or order.get("price") or (ask if side == "LONG" else bid))
            fee_obj = order.get("fee") or {}
            fee_cost = float(fee_obj.get("cost") or 0.0)
            return FillResult(
                order_id=str(order.get("id", f"CCXT-{uuid.uuid4().hex[:8].upper()}")),
                symbol=symbol,
                side=side,
                qty=qty,
                fill_price=round(fill_px, 6),
                fee_usd=round(fee_cost, 6),
                timestamp_utc=datetime.now(timezone.utc).isoformat(),
                broker_provider=self.provider_name,
            )
        finally:
            await client.close()


class FailoverLiveBroker(LiveBrokerBase):
    """Tries Alpaca REST v2 first; automatically fails over to CCXT if Alpaca fails."""

    provider_name = "Alpaca->CCXT Failover"

    def __init__(self) -> None:
        self.alpaca = LiveAlpacaBroker()
        self.ccxt = CcxtLiveBroker()

    async def verify_connection(self) -> None:
        errors: list[str] = []
        if _has_alpaca_keys():
            try:
                await self.alpaca.verify_connection()
                self.provider_name = self.alpaca.provider_name
                return
            except Exception as exc:
                errors.append(f"Alpaca failed: {exc}")
        if _has_ccxt_keys():
            try:
                await self.ccxt.verify_connection()
                self.provider_name = self.ccxt.provider_name
                return
            except Exception as exc:
                errors.append(f"CCXT failed: {exc}")
        if errors:
            raise RuntimeError("Live broker check failed — " + " | ".join(errors))

    async def execute_market_order(
        self, symbol: str, side: str, qty: float, bid: float, ask: float
    ) -> FillResult:
        errors: list[str] = []
        if _has_alpaca_keys():
            try:
                res = await self.alpaca.execute_market_order(symbol, side, qty, bid, ask)
                self.provider_name = res.broker_provider
                return res
            except Exception as exc:
                errors.append(f"Alpaca failed: {exc}")
        if _has_ccxt_keys():
            try:
                res = await self.ccxt.execute_market_order(symbol, side, qty, bid, ask)
                self.provider_name = res.broker_provider
                return res
            except Exception as exc:
                errors.append(f"CCXT failed: {exc}")
        detail = " | ".join(errors) if errors else "No live broker credentials configured."
        raise RuntimeError(f"Live execution failed — {detail}")


async def route_order(
    execution_mode: str,
    symbol: str,
    side: str,
    qty: float,
    bid: float,
    ask: float,
) -> FillResult:
    if execution_mode.upper() == "PAPER":
        return PaperBroker().execute_market_order(symbol, side, qty, bid, ask)
    return await FailoverLiveBroker().execute_market_order(symbol, side, qty, bid, ask)
