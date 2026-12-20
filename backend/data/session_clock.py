"""Authoritative timezone-aware market session clock for QuantDesk Desktop.

Trading windows:
- NSE Kenya:           09:00 - 15:00 EAT (Mon-Fri, excl. KE public holidays)
- US Equities/Indices: 09:30 - 16:00 ET  (Mon-Fri, excl. US fixed holidays)
- Forex / Metals:      24/5 (Sun 17:00 ET - Fri 17:00 ET)
- Crypto Spot / Perp:  24/7
"""

from datetime import datetime, timezone
from typing import Dict, Any
from zoneinfo import ZoneInfo

EAT = ZoneInfo("Africa/Nairobi")
ET = ZoneInfo("America/New_York")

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

US_HOLIDAYS_MMDD = {
    "01-01",
    "06-19",
    "07-04",
    "12-25",
}


def get_session_info(
    venue: str,
    now: datetime | None = None,
    has_bars: bool = True,
    has_feed_error: bool = False,
) -> Dict[str, Any]:
    ts = now or datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)

    session_state = "OPEN"
    window_label = "24/7 Continuous"
    reason = "Market open"

    if venue in ("crypto_spot", "crypto_perp"):
        session_state = "OPEN"
        window_label = "24/7 Crypto"
        reason = "24/7 live market"
    elif venue in ("forex", "metals"):
        ny = ts.astimezone(ET)
        wd = ny.weekday()  # Mon=0 .. Sun=6
        mins = ny.hour * 60 + ny.minute
        window_label = "24/5 (Sun 17:00–Fri 17:00 ET)"
        if wd == 5:
            session_state = "CLOSED"
            reason = "Weekend close — reopens Sun 17:00 ET"
        elif wd == 4 and mins >= 17 * 60:
            session_state = "CLOSED"
            reason = "Friday 17:00 ET close — reopens Sun 17:00 ET"
        elif wd == 6 and mins < 17 * 60:
            session_state = "CLOSED"
            reason = "Sunday pre-open — opens 17:00 ET"
        else:
            session_state = "OPEN"
            reason = "24/5 session active"
    elif venue in ("us_equities", "us_indices"):
        ny = ts.astimezone(ET)
        wd = ny.weekday()
        mmdd = ny.strftime("%m-%d")
        mins = ny.hour * 60 + ny.minute
        window_label = "09:30–16:00 ET (Mon–Fri)"
        if wd >= 5:
            session_state = "CLOSED"
            reason = "US weekend close — serving last-known EOD"
        elif mmdd in US_HOLIDAYS_MMDD:
            session_state = "CLOSED"
            reason = "US market holiday — serving last-known EOD"
        elif 9 * 60 + 30 <= mins < 16 * 60:
            session_state = "OPEN"
            reason = "US regular session active"
        elif 16 * 60 <= mins < 20 * 60:
            session_state = "POST_CLOSE"
            reason = "US post-close — regular polling paused"
        else:
            session_state = "CLOSED"
            reason = "Outside 09:30–16:00 ET — serving EOD cache"
    elif venue == "nse_kenya":
        eat = ts.astimezone(EAT)
        wd = eat.weekday()
        mmdd = eat.strftime("%m-%d")
        mins = eat.hour * 60 + eat.minute
        window_label = "09:00–15:00 EAT (Mon–Fri)"
        if wd >= 5:
            session_state = "CLOSED"
            reason = "NSE weekend close — serving CSV/SQLite settlement"
        elif mmdd in KENYA_HOLIDAYS_MMDD:
            session_state = "CLOSED"
            reason = "Kenya public holiday — serving CSV/SQLite settlement"
        elif 9 * 60 <= mins < 15 * 60:
            session_state = "OPEN"
            reason = "NSE Nairobi trading open"
        elif 15 * 60 <= mins < 16 * 60:
            session_state = "POST_CLOSE"
            reason = "NSE post-close settlement — polling paused"
        else:
            session_state = "CLOSED"
            reason = "Outside 09:00–15:00 EAT — serving CSV/SQLite EOD"

    is_open = session_state == "OPEN"
    if not has_bars or (is_open and has_feed_error):
        badge = "NO_FEED"
    elif not is_open:
        badge = "CLOSED"
    else:
        badge = "LIVE"

    return {
        "venue": venue,
        "sessionState": session_state,
        "badge": badge,
        "isOpen": is_open,
        "windowLabel": window_label,
        "reason": reason,
    }
