PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS bars (
    venue TEXT, symbol TEXT, interval TEXT,
    timestamp_utc TEXT, open REAL, high REAL, low REAL, close REAL, volume REAL,
    source TEXT, PRIMARY KEY (venue, symbol, interval, timestamp_utc)
);

CREATE TABLE IF NOT EXISTS trades (
    trade_id TEXT PRIMARY KEY, strategy_id TEXT, variant TEXT,
    symbol TEXT, side TEXT, qty REAL, entry_price REAL, exit_price REAL,
    net_pnl_usd REAL, stressed_net_pnl_usd REAL, exit_reason TEXT,
    recorded_at_utc TEXT
);

CREATE TABLE IF NOT EXISTS positions (
    position_id TEXT PRIMARY KEY, symbol TEXT, side TEXT,
    quantity REAL, entry_price REAL, stop_price REAL,
    unrealized_pnl_usd REAL, opened_at_utc TEXT
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp_utc TEXT, event_type TEXT, payload TEXT
);

CREATE TABLE IF NOT EXISTS api_quota (
    provider TEXT NOT NULL,
    date_utc TEXT NOT NULL,
    calls_used INTEGER NOT NULL DEFAULT 0,
    daily_limit INTEGER NOT NULL,
    last_call_utc TEXT,
    last_status TEXT,
    last_error TEXT,
    PRIMARY KEY (provider, date_utc)
);

CREATE TABLE IF NOT EXISTS trade_attribution (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trade_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    venue TEXT NOT NULL,
    strategy_id TEXT NOT NULL,
    strategy_variant TEXT NOT NULL,
    signal_factor TEXT NOT NULL,
    market_regime TEXT NOT NULL,
    entry_reason TEXT NOT NULL,
    outcome TEXT NOT NULL,
    net_pnl_usd REAL NOT NULL,
    winning_factors TEXT NOT NULL,
    losing_factors TEXT NOT NULL,
    recorded_at_utc TEXT NOT NULL
);
