"""BOSWaves Trend Engine & Technical Screener mathematical core."""

import math
from typing import Any, Dict, List, Optional


def _round_px(v: float) -> float:
    if v >= 100:
        return round(v, 2)
    if v >= 10:
        return round(v, 3)
    return round(v, 5)


def compute_alma_series(
    values: List[float], length: int = 34, offset: float = 0.85, sigma: float = 6.0
) -> List[float]:
    out: List[float] = []
    if not values:
        return out
    for i in range(len(values)):
        win = min(length, i + 1)
        m = offset * (win - 1)
        s = max(win / sigma, 1e-6)
        w_sum = 0.0
        v_sum = 0.0
        for j in range(win):
            w = math.exp(-((j - m) ** 2) / (2.0 * s * s))
            w_sum += w
            v_sum += values[i - (win - 1 - j)] * w
        out.append(v_sum / w_sum if w_sum > 0 else values[i])
    return out


def compute_ema_series(values: List[float], period: int) -> List[float]:
    out: List[float] = []
    if not values:
        return out
    k = 2.0 / (period + 1)
    ema = values[0]
    for i, v in enumerate(values):
        ema = v if i == 0 else v * k + ema * (1.0 - k)
        out.append(ema)
    return out


def compute_atr_series(bars: List[Dict[str, Any]], period: int = 14) -> List[float]:
    if not bars:
        return []
    trs: List[float] = []
    for i, b in enumerate(bars):
        high = float(b["high"])
        low = float(b["low"])
        if i == 0:
            trs.append(max(high - low, 1e-8))
        else:
            prev_c = float(bars[i - 1]["close"])
            trs.append(max(high - low, abs(high - prev_c), abs(low - prev_c), 1e-8))
    atrs: List[float] = []
    running = trs[0]
    for i, tr in enumerate(trs):
        if i < period:
            running = sum(trs[: i + 1]) / (i + 1)
        else:
            running = (running * (period - 1) + tr) / period
        atrs.append(max(running, 1e-8))
    return atrs


def compute_rsi14(closes: List[float], period: int = 14) -> float:
    if len(closes) < 2:
        return 50.0
    gains = 0.0
    losses = 0.0
    start = max(1, len(closes) - period)
    for i in range(start, len(closes)):
        diff = closes[i] - closes[i - 1]
        if diff >= 0:
            gains += diff
        else:
            losses += -diff
    count = max(len(closes) - start, 1)
    avg_gain = gains / count
    avg_loss = losses / count
    if avg_loss <= 1e-12:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return round(100.0 - 100.0 / (1.0 + rs), 2)


def _sma_series(values: List[float], period: int) -> List[float]:
    out: List[float] = []
    for i in range(len(values)):
        s = max(0, i - period + 1)
        win = values[s : i + 1]
        out.append(sum(win) / max(len(win), 1))
    return out


def compute_stochastic_snapshot(
    bars: List[Dict[str, Any]],
    period_k: int = 14,
    smooth_k: int = 3,
    period_d: int = 3,
) -> Dict[str, Any]:
    """Standard TradingView Stochastic Oscillator (%K=14, Smooth=3, %D=3)
    with Exit-the-Zone Reversal Filter and Don't-Enter-Yet Hold Filter.
    """
    n = len(bars)
    if n < 3:
        return {
            "periodK": period_k,
            "smoothK": smooth_k,
            "periodD": period_d,
            "k": 0.0,
            "d": 0.0,
            "prevK": 0.0,
            "prevD": 0.0,
            "separation": 0.0,
            "angle": 0.0,
            "zone": "INSUFFICIENT",
            "signal": "NO_DATA",
            "dontEnterYet": False,
            "sufficientBars": False,
        }

    raw_k: List[float] = []
    for i in range(n):
        start = max(0, i - period_k + 1)
        window = bars[start : i + 1]
        ll = min(float(b["low"]) for b in window)
        hh = max(float(b["high"]) for b in window)
        rng = hh - ll
        val = ((float(bars[i]["close"]) - ll) / rng) * 100.0 if rng > 1e-12 else 50.0
        raw_k.append(max(0.0, min(100.0, val)))

    k_series = _sma_series(raw_k, smooth_k)
    d_series = _sma_series(k_series, period_d)

    curr_k, curr_d = k_series[-1], d_series[-1]
    prev_k, prev_d = k_series[-2], d_series[-2]
    sep = round(curr_k - curr_d, 2)
    angle = round((curr_k - curr_d) - (prev_k - prev_d), 2)

    lookback = range(max(0, n - 6), n - 1)
    was_both_os = any(k_series[i] < 20.0 and d_series[i] < 20.0 for i in lookback)
    was_both_ob = any(k_series[i] > 80.0 and d_series[i] > 80.0 for i in lookback)

    bull_cross = prev_k <= prev_d and curr_k > curr_d
    bear_cross = prev_k >= prev_d and curr_k < curr_d
    both_below_20 = curr_k < 20.0 and curr_d < 20.0
    both_above_80 = curr_k > 80.0 and curr_d > 80.0
    exited_os = was_both_os and (curr_k >= 20.0 or curr_d >= 20.0)
    exited_ob = was_both_ob and (curr_k <= 80.0 or curr_d <= 80.0)

    if both_below_20 or curr_k < 20.0:
        zone = "OVERSOLD"
    elif both_above_80 or curr_k > 80.0:
        zone = "OVERBOUGHT"
    else:
        zone = "NEUTRAL"

    signal = "NEUTRAL"
    dont_enter_yet = False
    if exited_os and bull_cross:
        signal = "BULLISH_EXIT_CROSS"
    elif exited_ob and bear_cross:
        signal = "BEARISH_EXIT_CROSS"
    elif both_below_20:
        signal = "PINNED_OVERSOLD"
        dont_enter_yet = True
    elif both_above_80:
        signal = "PINNED_OVERBOUGHT"
        dont_enter_yet = True
    elif bull_cross and curr_k < 55.0:
        signal = "EARLY_BULL"
    elif bear_cross and curr_k > 45.0:
        signal = "EARLY_BEAR"
    elif curr_k > curr_d and curr_k < 50.0 and angle > 0:
        signal = "EARLY_BULL"
    elif curr_k < curr_d and curr_k > 50.0 and angle < 0:
        signal = "EARLY_BEAR"

    return {
        "periodK": period_k,
        "smoothK": smooth_k,
        "periodD": period_d,
        "k": round(curr_k, 1),
        "d": round(curr_d, 1),
        "prevK": round(prev_k, 1),
        "prevD": round(prev_d, 1),
        "separation": sep,
        "angle": angle,
        "zone": zone,
        "signal": signal,
        "dontEnterYet": dont_enter_yet,
        "sufficientBars": n >= period_k,
    }


def compute_net_risk_reward(
    entry_price: float,
    stop_distance: float,
    target_multiple: float = 2.0,
    spread_bps: float = 0.0,
    slippage_bps: float = 2.0,
) -> float:
    if entry_price <= 0 or stop_distance <= 0:
        return 0.0
    gross_reward = stop_distance * target_multiple
    round_trip_cost = entry_price * ((spread_bps + slippage_bps) / 10_000.0)
    net_reward = max(0.0, gross_reward - round_trip_cost)
    eff_risk = stop_distance + round_trip_cost * 0.5
    return round(net_reward / max(eff_risk, 1e-8), 2)


def compute_macd(closes: List[float]) -> Dict[str, Any]:
    if len(closes) < 4:
        return {"line": 0.0, "signal": 0.0, "histogram": 0.0, "status": "BEARISH"}
    ema12 = compute_ema_series(closes, 12)
    ema26 = compute_ema_series(closes, 26)
    macd_line = [ema12[i] - ema26[i] for i in range(len(closes))]
    sig = compute_ema_series(macd_line, 9)
    l = macd_line[-1]
    s = sig[-1]
    h = l - s
    return {
        "line": round(l, 5),
        "signal": round(s, 5),
        "histogram": round(h, 5),
        "status": "BULLISH" if l >= s else "BEARISH",
    }


def compute_boswaves_projection(
    venue: str,
    symbol: str,
    interval: str,
    bars: List[Dict[str, Any]],
    stop_lookback: int = 12,
    extend_bars: int = 30,
) -> Optional[Dict[str, Any]]:
    if not bars:
        return None
    closes = [float(b["close"]) for b in bars]
    alma_series = compute_alma_series(closes, 34, 0.85, 6.0)
    atr_series = compute_atr_series(bars, 14)

    i = len(bars) - 1
    alma = alma_series[i]
    atr = atr_series[i]
    lookback = max(0, i - 3)
    slope_score = (alma - alma_series[lookback]) / max(atr, 1e-8)

    dev_start = max(0, i - 33)
    dev_slice = [abs(closes[k] - alma_series[k]) for k in range(dev_start, i + 1)]
    dev_band = (sum(dev_slice) / max(len(dev_slice), 1)) * 0.65
    dev_upper = alma + dev_band
    dev_lower = alma - dev_band

    slope_min = 0.08
    close = closes[i]
    if close > alma and slope_score > slope_min:
        trend_state = "BULLISH"
    elif close < alma and slope_score < -slope_min:
        trend_state = "BEARISH"
    else:
        trend_state = "NEUTRAL"

    dist_score = abs(close - alma) / max(atr, 1e-8)
    conviction = max(0.0, min(1.0, abs(slope_score) * 2.0 + dist_score * 0.35))
    regime = "TREND" if abs(slope_score) >= slope_min else "CHOP"
    direction = (
        "LONG"
        if trend_state == "BULLISH"
        else "SHORT"
        if trend_state == "BEARISH"
        else ("LONG" if close >= alma else "SHORT")
    )

    recent_slice = bars[max(0, len(bars) - stop_lookback) :]
    raw_stop = (
        min(float(b["low"]) for b in recent_slice)
        if direction == "LONG"
        else max(float(b["high"]) for b in recent_slice)
    )
    raw_dist = abs(close - raw_stop)
    stop_dist = max(0.75 * atr, min(3.0 * atr, raw_dist if raw_dist > 0 else atr))
    stop_price = close - stop_dist if direction == "LONG" else close + stop_dist

    targets = []
    for m in (1, 2, 3, 4):
        px = close + m * stop_dist if direction == "LONG" else close - m * stop_dist
        approaching = abs(close - px) <= 0.35 * stop_dist
        targets.append(
            {
                "multiple": m,
                "label": f"{m}R",
                "price": _round_px(px),
                "approaching": approaching,
            }
        )

    return {
        "venue": venue,
        "symbol": symbol,
        "interval": interval,
        "direction": direction,
        "trendState": trend_state,
        "regime": regime,
        "alma": _round_px(alma),
        "devUpper": _round_px(dev_upper),
        "devLower": _round_px(dev_lower),
        "atr": _round_px(atr),
        "slopeScore": round(slope_score, 4),
        "conviction": round(conviction, 3),
        "entryPrice": _round_px(close),
        "stopPrice": _round_px(stop_price),
        "stopDistance": _round_px(stop_dist),
        "riskRewardT1": 1.0,
        "riskRewardT2": 2.0,
        "extendBars": extend_bars,
        "targets": targets,
    }


def build_screener_row(
    venue: str,
    venue_label: str,
    symbol: str,
    name: str,
    interval: str,
    bars: List[Dict[str, Any]],
    session_state: str = "OPEN",
    spread_bps: float = 0.0,
) -> Dict[str, Any]:
    if not bars:
        return {
            "venue": venue,
            "venueLabel": venue_label,
            "symbol": symbol,
            "name": name,
            "interval": interval,
            "lastPrice": 0,
            "changePct": 0,
            "rsi14": None,
            "macdLine": 0,
            "macdSignal": 0,
            "macdHistogram": 0,
            "macdStatus": "BEARISH",
            "emaTrend": "SIDEWAYS",
            "rvol": 0,
            "rating": "NO_FEED",
            "conviction": 0,
            "estimatedRR": 0.0,
            "executable": False,
            "sessionState": session_state,
            "sessionBadge": "NO_FEED",
            "stochastic": None,
            "trendState": "NEUTRAL",
            "slopeScore": 0,
            "atr": 0,
            "barCount": 0,
            "adapterStatus": "OFFLINE",
            "boswaves": None,
        }

    closes = [float(b["close"]) for b in bars]
    last_px = closes[-1]
    prev_px = closes[-2] if len(closes) > 1 else last_px
    change_pct = ((last_px - prev_px) / prev_px * 100.0) if prev_px > 0 else 0.0
    rsi14 = compute_rsi14(closes, 14)
    macd = compute_macd(closes)
    ema20 = compute_ema_series(closes, 20)[-1]
    ema50 = compute_ema_series(closes, 50)[-1]
    ema_trend = (
        "UPTREND"
        if ema20 > ema50 and last_px >= ema20
        else "DOWNTREND"
        if ema20 < ema50 and last_px <= ema20
        else "SIDEWAYS"
    )
    vols = [float(b.get("volume", 0.0)) for b in bars[-21:-1]]
    avg_vol = sum(vols) / len(vols) if vols else float(bars[-1].get("volume", 1.0))
    rvol = round(float(bars[-1].get("volume", 0.0)) / max(avg_vol, 1.0), 2)
    stoch = compute_stochastic_snapshot(bars)
    bw = compute_boswaves_projection(venue, symbol, interval, bars)
    base_conv = bw["conviction"] if bw else 0.0
    stoch_boost = (
        0.22
        if stoch["signal"] in ("BULLISH_EXIT_CROSS", "BEARISH_EXIT_CROSS")
        else -0.18
        if stoch["dontEnterYet"]
        else max(-0.06, min(0.14, abs(stoch["separation"]) * 0.008 + abs(stoch["angle"]) * 0.006))
    )
    conviction = round(max(0.05, min(0.99, base_conv + stoch_boost)), 3)
    trend_state = bw["trendState"] if bw else "NEUTRAL"
    if bw:
        bw["conviction"] = conviction
    est_rr = (
        compute_net_risk_reward(bw["entryPrice"], bw["stopDistance"], 2.0, spread_bps, 2.0)
        if bw
        else 0.0
    )

    is_live = session_state == "OPEN"
    bull_aligned = trend_state == "BULLISH" and (ema_trend == "UPTREND" or macd["status"] == "BULLISH")
    bear_aligned = trend_state == "BEARISH" and (ema_trend == "DOWNTREND" or macd["status"] == "BEARISH")
    executable = False
    veto_reason: Optional[str] = None

    if not is_live:
        rating = "CLOSED"
        veto_reason = f"Market {session_state} — live execution paused"
    elif stoch["dontEnterYet"]:
        rating = "Neutral"
        veto_reason = f"DON'T ENTER YET: Stoch {stoch['signal']} ({stoch['k']}/{stoch['d']})"
    elif stoch["signal"] == "BULLISH_EXIT_CROSS" and bull_aligned and est_rr >= 1.75 and conviction >= 0.70:
        rating = "Strong Buy"
        executable = True
    elif stoch["signal"] == "BEARISH_EXIT_CROSS" and bear_aligned and est_rr >= 1.75 and conviction >= 0.70:
        rating = "Strong Sell"
        executable = True
    elif (stoch["signal"] == "BULLISH_EXIT_CROSS" or (stoch["signal"] == "EARLY_BULL" and trend_state == "BULLISH") or (bull_aligned and est_rr >= 1.35)):
        rating = "Buy"
    elif (stoch["signal"] == "BEARISH_EXIT_CROSS" or (stoch["signal"] == "EARLY_BEAR" and trend_state == "BEARISH") or (bear_aligned and est_rr >= 1.35)):
        rating = "Sell"
    else:
        rating = "Neutral"

    return {
        "venue": venue,
        "venueLabel": venue_label,
        "symbol": symbol,
        "name": name,
        "interval": interval,
        "lastPrice": _round_px(last_px),
        "changePct": round(change_pct, 2),
        "rsi14": rsi14,
        "macdLine": macd["line"],
        "macdSignal": macd["signal"],
        "macdHistogram": macd["histogram"],
        "macdStatus": macd["status"],
        "emaTrend": ema_trend,
        "rvol": rvol,
        "rating": rating,
        "conviction": conviction,
        "estimatedRR": est_rr,
        "executable": executable,
        "vetoReason": veto_reason,
        "sessionState": session_state,
        "sessionBadge": "LIVE" if is_live else "CLOSED",
        "stochastic": stoch,
        "trendState": trend_state,
        "slopeScore": bw["slopeScore"] if bw else 0.0,
        "atr": bw["atr"] if bw else 0.0,
        "barCount": len(bars),
        "adapterStatus": "LIVE" if is_live else "CACHED",
        "boswaves": bw,
    }
