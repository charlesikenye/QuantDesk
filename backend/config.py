"""System thresholds, API credentials, flexible execution mode, and hard risk limits.

Automatically loads .env file (without overwriting variables already set in the
runtime environment) so local and cloud-injected credentials coexist seamlessly.
"""

from dataclasses import dataclass
import os
from typing import List


def load_dotenv_file(path: str = ".env") -> None:
    """Load key=value pairs from .env into os.environ without overriding existing vars."""
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_dotenv_file()


@dataclass(frozen=True)
class RiskConfig:
    STARTING_CAPITAL_USD: float = 50.0
    MAX_RISK_PER_TRADE_PCT: float = 0.01
    MAX_CONCURRENT_POSITIONS: int = 1
    MAX_TRADES_PER_SESSION: int = 3
    CONSECUTIVE_LOSS_LOCKOUT: int = 2
    DAILY_LOSS_LIMIT_PCT: float = 0.02
    WEEKLY_LOSS_LIMIT_PCT: float = 0.05
    MAX_DRAWDOWN_PCT: float = 0.15
    MAX_SINGLE_POSITION_EXPOSURE_PCT: float = 0.35
    MAX_SECTOR_EXPOSURE_PCT: float = 0.50
    KILL_SWITCH_RESET_CODE: str = "QUANT-RESET"


RISK = RiskConfig()

RAPIDAPI_FINANCE_KEY = os.environ.get("RAPIDAPI_FINANCE_KEY", "").strip()
TWELVEDATA_API_KEY = os.environ.get("TWELVEDATA_API_KEY", "").strip()
ALPHAVANTAGE_API_KEY = os.environ.get("ALPHAVANTAGE_API_KEY", "").strip()
FIXER_API_KEY = os.environ.get("FIXER_API_KEY", "").strip()
_LEGACY_NSE_KEY = os.environ.get("RAPIDAPI_NSE_KEY", "").strip()
INFOWAY_API_KEY = os.environ.get("INFOWAY_API_KEY", "").strip() or (
    _LEGACY_NSE_KEY if _LEGACY_NSE_KEY.endswith("-infoway") else ""
)

# Flexible execution policy: Paper and Live adapters coexist cleanly
AGENT_ACTIVATION_POLICY = os.environ.get(
    "AGENT_ACTIVATION_POLICY", "PAPER_EVALUATION_AND_ALIVE"
)
EXECUTION_MODE = (
    "LIVE" if os.environ.get("EXECUTION_MODE", "PAPER").strip().upper() == "LIVE" else "PAPER"
)

# Primary broker (Alpaca REST v2)
ALPACA_API_KEY = os.environ.get("ALPACA_API_KEY", "").strip()
ALPACA_API_SECRET = os.environ.get("ALPACA_API_SECRET", "").strip()
ALPACA_BASE_URL = os.environ.get("ALPACA_BASE_URL", "https://paper-api.alpaca.markets").strip()

# Alternative / fallback broker abstraction via CCXT
CCXT_EXCHANGE = os.environ.get("CCXT_EXCHANGE", "binance").strip().lower()
CCXT_API_KEY = os.environ.get("CCXT_API_KEY", "").strip()
CCXT_API_SECRET = os.environ.get("CCXT_API_SECRET", "").strip()
CCXT_PASSWORD = os.environ.get("CCXT_PASSWORD", "").strip()
CCXT_SANDBOX = os.environ.get("CCXT_SANDBOX", "false").strip().lower() in ("1", "true", "yes")

MIN_BARS_PAPER_EVAL = 5
MIN_BARS_CRYPTO_EVAL = 5

DAILY_QUOTA_LIMITS = {
    "nse_direct": 500,
    "alphavantage": int(os.environ.get("ALPHAVANTAGE_DAILY_LIMIT", "25")),
    "fixer": int(os.environ.get("FIXER_DAILY_LIMIT", "100")),
    "rapidapi_finance": 1500,
    "twelvedata": 800,
    "infoway": 60,
    "yfinance": 2000,
    "ccxt": 2400,
}

ASSET_CLASSES = (
    "crypto_spot",
    "crypto_perp",
    "forex",
    "metals",
    "us_equities",
    "us_indices",
    "nse_kenya",
)

POLL_INTERVAL_SECONDS = 60
MAX_SCREENER_UNIVERSE = int(os.environ.get("MAX_SCREENER_UNIVERSE", "500"))


def get_config_warnings() -> List[str]:
    """Return non-blocking soft warnings for optional/auxiliary keys that are missing."""
    warnings: List[str] = []
    if not (
        os.environ.get("TWELVEDATA_API_KEY", "").strip()
        or os.environ.get("ALPHAVANTAGE_API_KEY", "").strip()
    ):
        warnings.append("market_data: TWELVEDATA_API_KEY / ALPHAVANTAGE_API_KEY unset — relying on public feeds.")
    return warnings
