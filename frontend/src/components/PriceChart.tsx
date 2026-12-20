import { useEffect, useState } from 'react';
import type {
  BosWavesProjection,
  CandleBar,
  MarketVenueId,
  TapeEntry,
} from '../types/desk.ts';
import { buildApiUrl } from '../lib/api.ts';

interface PriceChartProps {
  activeVenue: MarketVenueId;
  activeSymbol: string;
  activeInterval: string;
  tape: TapeEntry[];
  onSelectInstrument: (
    venue: MarketVenueId,
    symbol: string,
    interval: string,
  ) => void;
}

const INTERVALS = ['1m', '5m', '15m', '1h', '4h', '1d'];

function fmtPrice(v: number): string {
  if (v >= 1000) {
    return v.toLocaleString('en-US', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }
  if (v >= 10) return v.toFixed(2);
  return v.toFixed(4);
}

export function PriceChart({
  activeVenue,
  activeSymbol,
  activeInterval,
  tape,
  onSelectInstrument,
}: PriceChartProps) {
  const [candles, setCandles] = useState<CandleBar[]>([]);
  const [boswaves, setBoswaves] = useState<BosWavesProjection | null>(null);
  const [loading, setLoading] = useState(true);
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  const [showVwap, setShowVwap] = useState(true);
  const [showAlma, setShowAlma] = useState(true);
  const [showTargets, setShowTargets] = useState(true);

  useEffect(() => {
    if (!activeSymbol) {
      setCandles([]);
      setBoswaves(null);
      setLoading(false);
      return;
    }
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      try {
        const res = await fetch(
          buildApiUrl(
            `/api/candles?venue=${encodeURIComponent(activeVenue)}&symbol=${encodeURIComponent(
              activeSymbol,
            )}&interval=${encodeURIComponent(activeInterval)}`,
          ),
        );
        if (!res.ok) return;
        const json = (await res.json()) as {
          candles: CandleBar[];
          boswaves?: BosWavesProjection | null;
        };
        if (!cancelled && Array.isArray(json.candles)) {
          setCandles(json.candles);
          setBoswaves(json.boswaves ?? null);
          setHoverIdx(null);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void load();
    const timer = setInterval(() => void load(), 15_000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [activeVenue, activeSymbol, activeInterval]);

  const visible = candles.slice(-64);
  const latest = visible[visible.length - 1];
  const inspected =
    hoverIdx !== null && visible[hoverIdx] ? visible[hoverIdx] : latest;

  const width = 920;
  const height = 320;
  const padLeft = 14;
  const padRight = 76;
  const padTop = 18;
  const padBottom = 38;
  const totalPlotW = width - padLeft - padRight;
  const hasProjection = Boolean(showTargets && boswaves && visible.length > 0);
  const projW = hasProjection ? 170 : 0;
  const barsPlotW = totalPlotW - projW;
  const chartH = height - padTop - padBottom;

  let minP = Infinity;
  let maxP = -Infinity;
  let maxVol = 1;
  for (const b of visible) {
    minP = Math.min(minP, b.low, showAlma ? b.almaLower : b.low);
    maxP = Math.max(maxP, b.high, showAlma ? b.almaUpper : b.high);
    maxVol = Math.max(maxVol, b.volume);
  }
  if (hasProjection && boswaves) {
    minP = Math.min(minP, boswaves.stopPrice, ...boswaves.targets.map((t) => t.price));
    maxP = Math.max(maxP, boswaves.stopPrice, ...boswaves.targets.map((t) => t.price));
  }
  if (!Number.isFinite(minP) || minP === maxP) {
    minP = 0;
    maxP = 100;
  }
  const priceSpan = Math.max(maxP - minP, 1e-6);
  const yFor = (p: number) =>
    padTop + ((maxP - p) / priceSpan) * (chartH * 0.84);
  const stepX = visible.length > 0 ? barsPlotW / visible.length : barsPlotW;
  const candleW = Math.max(3, Math.min(9.5, stepX * 0.65));

  const vwapPoints = visible
    .map(
      (b, i) =>
        `${(padLeft + (i + 0.5) * stepX).toFixed(1)},${yFor(b.vwap).toFixed(1)}`,
    )
    .join(' ');
  const almaPoints = visible
    .map(
      (b, i) =>
        `${(padLeft + (i + 0.5) * stepX).toFixed(1)},${yFor(b.alma).toFixed(1)}`,
    )
    .join(' ');
  const almaUpperPoints = visible
    .map(
      (b, i) =>
        `${(padLeft + (i + 0.5) * stepX).toFixed(1)},${yFor(b.almaUpper).toFixed(1)}`,
    )
    .join(' ');
  const almaLowerPoints = visible
    .map(
      (b, i) =>
        `${(padLeft + (i + 0.5) * stepX).toFixed(1)},${yFor(b.almaLower).toFixed(1)}`,
    )
    .join(' ');

  // Polygon path for shaded BOSWaves Deviation Ribbon
  const ribbonPolygon =
    visible.length > 1
      ? [
          ...visible.map(
            (b, i) =>
              `${(padLeft + (i + 0.5) * stepX).toFixed(1)},${yFor(b.almaUpper).toFixed(1)}`,
          ),
          ...visible
            .slice()
            .reverse()
            .map(
              (b, revIdx) =>
                `${(
                  padLeft +
                  (visible.length - 1 - revIdx + 0.5) * stepX
                ).toFixed(1)},${yFor(b.almaLower).toFixed(1)}`,
            ),
        ].join(' ')
      : '';

  const liqHigh = latest?.liquidityZoneHigh;
  const liqLow = latest?.liquidityZoneLow;
  const projStartX = padLeft + barsPlotW;
  const projEndX = width - padRight;

  return (
    <section className="rounded-lg border border-[#334155] bg-[#0F1624] flex flex-col">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#334155] px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
            Price Chart · BOSWaves Ribbon
          </h2>

          <select
            aria-label="Select market instrument"
            value={activeSymbol ? `${activeVenue}::${activeSymbol}` : ''}
            onChange={(e) => {
              if (!e.target.value) return;
              const [v, s] = e.target.value.split('::');
              onSelectInstrument(v as MarketVenueId, s, activeInterval);
            }}
            className="rounded border border-[#334155] bg-[#090D16] px-2.5 py-1 text-xs font-mono text-[#f1f5f9] focus:outline-none focus:border-[#38bdf8]"
          >
            {!activeSymbol && (
              <option value="">Awaiting Scout lead...</option>
            )}
            {tape.length > 0 ? (
              tape.map((t) => (
                <option
                  key={`${t.venue}::${t.symbol}`}
                  value={`${t.venue}::${t.symbol}`}
                >
                  {t.symbol} · {t.venueLabel}
                </option>
              ))
            ) : (
              activeSymbol && (
                <option value={`${activeVenue}::${activeSymbol}`}>
                  {activeSymbol} · {activeVenue}
                </option>
              )
            )}
          </select>

          <div className="flex items-center gap-0.5 rounded border border-[#334155] bg-[#090D16] p-0.5">
            {INTERVALS.map((iv) => (
              <button
                key={iv}
                type="button"
                onClick={() => onSelectInstrument(activeVenue, activeSymbol, iv)}
                className={`px-2 py-0.5 text-[11px] font-mono rounded-sm transition-colors cursor-pointer ${
                  activeInterval === iv
                    ? 'bg-[#38bdf8] text-[#090D16] font-semibold'
                    : 'text-slate-400 hover:text-[#f1f5f9]'
                }`}
              >
                {iv}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <button
            type="button"
            onClick={() => setShowVwap((v) => !v)}
            className={`px-2 py-0.5 rounded border text-[11px] font-mono cursor-pointer ${
              showVwap
                ? 'border-[#38bdf8]/60 text-[#38bdf8] bg-[#38bdf8]/10'
                : 'border-[#334155] text-slate-400'
            }`}
          >
            VWAP
          </button>
          <button
            type="button"
            onClick={() => setShowAlma((v) => !v)}
            className={`px-2 py-0.5 rounded border text-[11px] font-mono cursor-pointer ${
              showAlma
                ? 'border-amber-400/60 text-amber-300 bg-amber-400/10'
                : 'border-[#334155] text-slate-400'
            }`}
          >
            ALMA(34) Ribbon
          </button>
          <button
            type="button"
            onClick={() => setShowTargets((v) => !v)}
            className={`px-2 py-0.5 rounded border text-[11px] font-mono cursor-pointer ${
              showTargets
                ? 'border-[#34d399]/60 text-[#34d399] bg-[#34d399]/10'
                : 'border-[#334155] text-slate-400'
            }`}
          >
            1R–4R Zones
          </button>
        </div>
      </div>

      {/* Telemetry & BOSWaves Math Strip */}
      {inspected && (
        <div className="flex flex-wrap items-center gap-x-3.5 gap-y-1 border-b border-[#334155]/60 bg-[#090D16]/60 px-4 py-1.5 text-[11px] font-mono tabular-nums text-slate-300">
          <span>
            O <strong className="text-[#f1f5f9]">{fmtPrice(inspected.open)}</strong>
          </span>
          <span>
            H <strong className="text-[#34d399]">{fmtPrice(inspected.high)}</strong>
          </span>
          <span>
            L <strong className="text-[#fb7185]">{fmtPrice(inspected.low)}</strong>
          </span>
          <span>
            C <strong className="text-[#f1f5f9]">{fmtPrice(inspected.close)}</strong>
          </span>
          <span className="text-[#38bdf8]">VWAP {fmtPrice(inspected.vwap)}</span>
          <span className="text-amber-300">ALMA {fmtPrice(inspected.alma)}</span>
          {boswaves && (
            <>
              <span
                className={
                  boswaves.trendState === 'BULLISH'
                    ? 'text-[#34d399]'
                    : boswaves.trendState === 'BEARISH'
                      ? 'text-[#fb7185]'
                      : 'text-slate-400'
                }
              >
                {boswaves.trendState} · {boswaves.regime}
              </span>
              <span className="text-slate-300">
                Slope {boswaves.slopeScore.toFixed(2)}
              </span>
              <span className="text-[#38bdf8]">
                Conv {(boswaves.conviction * 100).toFixed(0)}%
              </span>
              <span className="text-slate-400">
                ATR {fmtPrice(boswaves.atr)}
              </span>
            </>
          )}
          <span className="ml-auto text-slate-400">
            {new Date(inspected.timestamp_utc).toLocaleTimeString()} · {inspected.source}
          </span>
        </div>
      )}

      <div className="relative p-2">
        {!activeSymbol ? (
          <div className="h-[320px] flex items-center justify-center text-xs text-slate-400 font-mono">
            Awaiting Tier 1 Scout to open an Active File...
          </div>
        ) : loading && visible.length === 0 ? (
          <div className="h-[320px] flex items-center justify-center text-xs text-slate-400">
            Loading historical bars...
          </div>
        ) : visible.length === 0 ? (
          <div className="h-[320px] flex items-center justify-center text-xs text-amber-400 font-mono">
            NO_DATA — Upstream feed returned 0 bars for {activeSymbol}
          </div>
        ) : (
          <svg
            viewBox={`0 0 ${width} ${height}`}
            className="w-full h-auto select-none"
            onMouseLeave={() => setHoverIdx(null)}
          >
            {/* Horizontal gridlines + Y-axis labels */}
            {[0, 0.25, 0.5, 0.75, 1].map((frac) => {
              const p = maxP - frac * priceSpan;
              const y = yFor(p);
              return (
                <g key={frac}>
                  <line
                    x1={padLeft}
                    y1={y}
                    x2={width - padRight}
                    y2={y}
                    stroke="#1e293b"
                    strokeWidth="1"
                  />
                  <text
                    x={width - padRight + 6}
                    y={y + 3}
                    fill="#94a3b8"
                    fontSize="10"
                    fontFamily="JetBrains Mono, monospace"
                  >
                    {fmtPrice(p)}
                  </text>
                </g>
              );
            })}

            {/* Forward BOSWaves Projection Risk/Reward Boxes (extendBars = 30) */}
            {hasProjection && boswaves && (
              <g>
                {/* Reward Zone (Entry -> TP4) */}
                {boswaves.targets.length > 0 && (() => {
                  const yEntry = yFor(boswaves.entryPrice);
                  const yTp4 = yFor(
                    boswaves.targets[boswaves.targets.length - 1].price,
                  );
                  const top = Math.min(yEntry, yTp4);
                  const boxH = Math.max(2, Math.abs(yTp4 - yEntry));
                  return (
                    <rect
                      x={projStartX}
                      y={top}
                      width={projW}
                      height={boxH}
                      fill="#34d399"
                      fillOpacity="0.08"
                    />
                  );
                })()}

                {/* Risk Box (Entry -> ATR Stop) */}
                {(() => {
                  const yEntry = yFor(boswaves.entryPrice);
                  const yStop = yFor(boswaves.stopPrice);
                  const top = Math.min(yEntry, yStop);
                  const boxH = Math.max(2, Math.abs(yStop - yEntry));
                  return (
                    <rect
                      x={projStartX}
                      y={top}
                      width={projW}
                      height={boxH}
                      fill="#fb7185"
                      fillOpacity="0.14"
                    />
                  );
                })()}

                {/* Projection Divider */}
                <line
                  x1={projStartX}
                  y1={padTop}
                  x2={projStartX}
                  y2={height - padBottom}
                  stroke="#334155"
                  strokeDasharray="2 3"
                />

                {/* Stop Loss Line */}
                <line
                  x1={projStartX}
                  y1={yFor(boswaves.stopPrice)}
                  x2={projEndX}
                  y2={yFor(boswaves.stopPrice)}
                  stroke="#fb7185"
                  strokeWidth="1.25"
                  strokeDasharray="4 2"
                />
                <text
                  x={projStartX + 6}
                  y={yFor(boswaves.stopPrice) - 3}
                  fill="#fb7185"
                  fontSize="9"
                  fontFamily="JetBrains Mono, monospace"
                >
                  SL {fmtPrice(boswaves.stopPrice)}
                </text>

                {/* 1R - 4R Profit Target Lines */}
                {boswaves.targets.map((t) => {
                  const yT = yFor(t.price);
                  return (
                    <g key={t.label}>
                      <line
                        x1={projStartX}
                        y1={yT}
                        x2={projEndX}
                        y2={yT}
                        stroke={t.approaching ? '#fbbf24' : '#34d399'}
                        strokeWidth={t.approaching ? '1.6' : '1.1'}
                        strokeDasharray="4 2"
                      />
                      <text
                        x={projStartX + 6}
                        y={yT - 3}
                        fill={t.approaching ? '#fbbf24' : '#34d399'}
                        fontSize="9"
                        fontWeight={t.approaching ? '700' : '500'}
                        fontFamily="JetBrains Mono, monospace"
                      >
                        {t.label} {fmtPrice(t.price)}
                        {t.approaching ? ' !' : ''}
                      </text>
                    </g>
                  );
                })}
              </g>
            )}

            {/* Liquidity Zones */}
            {liqHigh !== null && liqHigh !== undefined && (
              <g>
                <line
                  x1={padLeft}
                  y1={yFor(liqHigh)}
                  x2={projStartX}
                  y2={yFor(liqHigh)}
                  stroke="#fb7185"
                  strokeOpacity="0.4"
                  strokeDasharray="3 3"
                />
                <text
                  x={padLeft + 4}
                  y={yFor(liqHigh) - 4}
                  fill="#fb7185"
                  fontSize="9"
                  fontFamily="JetBrains Mono, monospace"
                >
                  LIQ HIGH {fmtPrice(liqHigh)}
                </text>
              </g>
            )}
            {liqLow !== null && liqLow !== undefined && (
              <g>
                <line
                  x1={padLeft}
                  y1={yFor(liqLow)}
                  x2={projStartX}
                  y2={yFor(liqLow)}
                  stroke="#34d399"
                  strokeOpacity="0.4"
                  strokeDasharray="3 3"
                />
                <text
                  x={padLeft + 4}
                  y={yFor(liqLow) + 10}
                  fill="#34d399"
                  fontSize="9"
                  fontFamily="JetBrains Mono, monospace"
                >
                  LIQ LOW {fmtPrice(liqLow)}
                </text>
              </g>
            )}

            {/* BOSWaves ALMA(34) Ribbon & Deviation Bands */}
            {showAlma && visible.length > 1 && (
              <>
                {ribbonPolygon && (
                  <polygon
                    points={ribbonPolygon}
                    fill="#fbbf24"
                    fillOpacity="0.09"
                  />
                )}
                <polyline
                  fill="none"
                  stroke="#fbbf24"
                  strokeOpacity="0.45"
                  strokeDasharray="3 3"
                  strokeWidth="1"
                  points={almaUpperPoints}
                />
                <polyline
                  fill="none"
                  stroke="#fbbf24"
                  strokeOpacity="0.45"
                  strokeDasharray="3 3"
                  strokeWidth="1"
                  points={almaLowerPoints}
                />
                <polyline
                  fill="none"
                  stroke="#fbbf24"
                  strokeWidth="1.75"
                  points={almaPoints}
                />
              </>
            )}

            {/* VWAP */}
            {showVwap && visible.length > 1 && (
              <polyline
                fill="none"
                stroke="#38bdf8"
                strokeWidth="1.6"
                points={vwapPoints}
              />
            )}

            {/* Conviction Gradient Candlesticks + Volume */}
            {visible.map((b, i) => {
              const cx = padLeft + (i + 0.5) * stepX;
              const isBull = b.close >= b.open;
              const color = isBull ? '#34d399' : '#fb7185';
              const conv = b.conviction ?? 0.55;
              const bodyOpacity = Math.max(0.35, Math.min(1, 0.35 + conv * 0.65));
              const yOpen = yFor(b.open);
              const yClose = yFor(b.close);
              const yHigh = yFor(b.high);
              const yLow = yFor(b.low);
              const bodyTop = Math.min(yOpen, yClose);
              const bodyH = Math.max(1.5, Math.abs(yClose - yOpen));

              const volH = (b.volume / maxVol) * (chartH * 0.14);
              const volY = height - padBottom - volH + 14;

              return (
                <g
                  key={b.timestamp_utc}
                  onMouseEnter={() => setHoverIdx(i)}
                  className="cursor-crosshair"
                >
                  <rect
                    x={padLeft + i * stepX}
                    y={padTop}
                    width={stepX}
                    height={chartH + 14}
                    fill={
                      hoverIdx === i
                        ? 'rgba(56, 189, 248, 0.07)'
                        : 'transparent'
                    }
                  />
                  <rect
                    x={cx - candleW / 2}
                    y={volY}
                    width={candleW}
                    height={volH}
                    fill={color}
                    fillOpacity="0.24"
                  />
                  <line
                    x1={cx}
                    y1={yHigh}
                    x2={cx}
                    y2={yLow}
                    stroke={color}
                    strokeOpacity={bodyOpacity}
                    strokeWidth="1.2"
                  />
                  <rect
                    x={cx - candleW / 2}
                    y={bodyTop}
                    width={candleW}
                    height={bodyH}
                    fill={color}
                    fillOpacity={bodyOpacity}
                  />
                  {b.isPivotHigh && (
                    <circle cx={cx} cy={yHigh - 5} r={2.2} fill="#fb7185" />
                  )}
                  {b.isPivotLow && (
                    <circle cx={cx} cy={yLow + 5} r={2.2} fill="#34d399" />
                  )}
                </g>
              );
            })}

            {/* Current Price Marker */}
            {latest && (
              <g>
                <line
                  x1={padLeft}
                  y1={yFor(latest.close)}
                  x2={width - padRight}
                  y2={yFor(latest.close)}
                  stroke="#38bdf8"
                  strokeOpacity="0.55"
                  strokeDasharray="2 2"
                />
                <rect
                  x={width - padRight + 2}
                  y={yFor(latest.close) - 8}
                  width={70}
                  height={16}
                  rx={3}
                  fill="#38bdf8"
                />
                <text
                  x={width - padRight + 6}
                  y={yFor(latest.close) + 3.5}
                  fill="#090D16"
                  fontSize="10"
                  fontWeight="700"
                  fontFamily="JetBrains Mono, monospace"
                >
                  {fmtPrice(latest.close)}
                </text>
              </g>
            )}
          </svg>
        )}
      </div>
    </section>
  );
}

