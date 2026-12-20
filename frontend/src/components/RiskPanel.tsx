import { useMemo, useState } from 'react';
import { AlertOctagon, RotateCcw, ShieldAlert, ShieldCheck } from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { PositionRecord, RiskState, TradeRecord } from '../types/desk.ts';

interface RiskPanelProps {
  risk: RiskState;
  positions: PositionRecord[];
  trades: TradeRecord[];
  onFlattenAll: () => Promise<void>;
  onTriggerKillSwitch: () => Promise<void>;
  onResetKillSwitch: (code: string) => Promise<{ ok: boolean; reason: string }>;
}

type CurveMetric = 'equity' | 'pnl';

interface CurvePoint {
  label: string;
  equity: number;
  cumulativePnl: number;
  detail: string;
  timestamp: string;
}

function fmtUsd(val: number): string {
  const sign = val > 0 ? '+' : '';
  return `${sign}$${val.toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function RiskPanel({
  risk,
  positions,
  trades,
  onFlattenAll,
  onTriggerKillSwitch,
  onResetKillSwitch,
}: RiskPanelProps) {
  const [resetCode, setResetCode] = useState('');
  const [resetError, setResetError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [curveMetric, setCurveMetric] = useState<CurveMetric>('equity');

  const curveData = useMemo<CurvePoint[]>(() => {
    const orderedTrades = [...trades].reverse();
    const points: CurvePoint[] = [
      {
        label: 'Start',
        equity: Number(risk.startingEquityUsd.toFixed(2)),
        cumulativePnl: 0,
        detail: 'Initial Paper Capital',
        timestamp: 'Session Open',
      },
    ];

    let runningPnl = 0;
    orderedTrades.forEach((t, idx) => {
      runningPnl += t.net_pnl_usd;
      points.push({
        label: `#${idx + 1}`,
        equity: Number((risk.startingEquityUsd + runningPnl).toFixed(2)),
        cumulativePnl: Number(runningPnl.toFixed(2)),
        detail: `${t.side} ${t.symbol} (${fmtUsd(t.net_pnl_usd)})`,
        timestamp: new Date(t.recorded_at_utc).toLocaleTimeString(),
      });
    });

    const netTotalPnl = Number(
      (risk.realizedPnlUsd + risk.unrealizedPnlUsd).toFixed(2),
    );
    if (positions.length > 0 || points.length === 1) {
      points.push({
        label: 'Live',
        equity: Number(risk.equityUsd.toFixed(2)),
        cumulativePnl: netTotalPnl,
        detail:
          positions.length > 0
            ? `Open ${positions[0].symbol} (${fmtUsd(risk.unrealizedPnlUsd)})`
            : 'Current Mark-to-Market',
        timestamp: 'Now',
      });
    }

    return points;
  }, [trades, positions, risk]);

  const totalNetPnl = risk.realizedPnlUsd + risk.unrealizedPnlUsd;
  const strokeColor = totalNetPnl >= 0 ? '#34d399' : '#fb7185';
  const fillGradId =
    totalNetPnl >= 0 ? 'qdRiskGradPos' : 'qdRiskGradNeg';

  const handleReset = async () => {
    setBusy(true);
    setResetError(null);
    const res = await onResetKillSwitch(resetCode);
    if (!res.ok) {
      setResetError(res.reason);
    } else {
      setResetCode('');
    }
    setBusy(false);
  };

  return (
    <section className="rounded-lg border border-[#334155] bg-[#0F1624] flex flex-col h-full">
      <div className="flex items-center justify-between gap-2 border-b border-[#334155] px-4 py-2.5">
        <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
          Risk Kernel
        </h2>

        <span
          className={`inline-flex items-center gap-1.5 text-xs font-mono font-semibold ${
            risk.killSwitchHalted ? 'text-[#fb7185]' : 'text-[#34d399]'
          }`}
        >
          {risk.killSwitchHalted ? (
            <>
              <ShieldAlert className="h-3.5 w-3.5" />
              HALTED
            </>
          ) : (
            <>
              <ShieldCheck className="h-3.5 w-3.5" />
              ARMED
            </>
          )}
        </span>
      </div>

      <div className="p-4 space-y-3.5 flex-1">
        {/* Equity & PnL Grid */}
        <div className="grid grid-cols-2 gap-3 font-mono tabular-nums">
          <div>
            <div className="text-[11px] text-slate-400">Account Equity</div>
            <div className="text-base font-semibold text-[#f1f5f9]">
              ${risk.equityUsd.toLocaleString('en-US', { minimumFractionDigits: 2 })}
            </div>
          </div>

          <div>
            <div className="text-[11px] text-slate-400">Unrealized PnL</div>
            <div
              className={`text-base font-semibold ${
                risk.unrealizedPnlUsd >= 0 ? 'text-[#34d399]' : 'text-[#fb7185]'
              }`}
            >
              {fmtUsd(risk.unrealizedPnlUsd)}
            </div>
          </div>

          <div>
            <div className="text-[11px] text-slate-400">Realized Daily PnL</div>
            <div
              className={`text-sm font-medium ${
                risk.dailyPnlUsd >= 0 ? 'text-[#34d399]' : 'text-[#fb7185]'
              }`}
            >
              {fmtUsd(risk.dailyPnlUsd)}
            </div>
          </div>

          <div>
            <div className="text-[11px] text-slate-400">Drawdown / Daily Loss</div>
            <div className="text-sm font-medium text-slate-200">
              {(risk.drawdownPct * 100).toFixed(2)}% / {(risk.dailyLossPct * 100).toFixed(2)}%
            </div>
          </div>
        </div>

        {/* Equity Curve & Cumulative PnL Chart (Recharts) */}
        <div className="border-t border-[#334155]/70 pt-3">
          <div className="flex items-center justify-between gap-2 mb-2">
            <span className="text-[11px] font-medium text-slate-300">
              {curveMetric === 'equity' ? 'Equity Curve' : 'Cumulative PnL'}
            </span>
            <div className="flex items-center rounded border border-[#334155] bg-[#090D16] p-0.5 text-[11px]">
              <button
                type="button"
                onClick={() => setCurveMetric('equity')}
                className={`px-2 py-0.5 rounded-sm transition-colors cursor-pointer ${
                  curveMetric === 'equity'
                    ? 'bg-[#38bdf8] text-[#090D16] font-semibold'
                    : 'text-slate-400 hover:text-[#f1f5f9]'
                }`}
              >
                Equity
              </button>
              <button
                type="button"
                onClick={() => setCurveMetric('pnl')}
                className={`px-2 py-0.5 rounded-sm transition-colors cursor-pointer ${
                  curveMetric === 'pnl'
                    ? 'bg-[#38bdf8] text-[#090D16] font-semibold'
                    : 'text-slate-400 hover:text-[#f1f5f9]'
                }`}
              >
                Cum. PnL
              </button>
            </div>
          </div>

          <div className="h-[118px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={curveData}
                margin={{ top: 4, right: 6, left: -12, bottom: 0 }}
              >
                <defs>
                  <linearGradient id={fillGradId} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor={strokeColor} stopOpacity={0.32} />
                    <stop offset="95%" stopColor={strokeColor} stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid
                  stroke="#1e293b"
                  strokeDasharray="3 3"
                  vertical={false}
                />
                <XAxis
                  dataKey="label"
                  tick={{ fill: '#94a3b8', fontSize: 10, fontFamily: 'JetBrains Mono' }}
                  axisLine={{ stroke: '#334155' }}
                  tickLine={false}
                />
                <YAxis
                  domain={
                    curveMetric === 'equity'
                      ? ['auto', 'auto']
                      : ['auto', 'auto']
                  }
                  tick={{ fill: '#94a3b8', fontSize: 10, fontFamily: 'JetBrains Mono' }}
                  axisLine={false}
                  tickLine={false}
                  tickFormatter={(v: number) =>
                    curveMetric === 'equity'
                      ? v >= 1000
                        ? `$${(v / 1000).toFixed(1)}k`
                        : `$${v.toFixed(2)}`
                      : `${v >= 0 ? '+' : ''}$${v.toFixed(2)}`
                  }
                />
                <ReferenceLine
                  y={curveMetric === 'equity' ? risk.startingEquityUsd : 0}
                  stroke="#475569"
                  strokeDasharray="3 3"
                />
                <Tooltip
                  content={({ active, payload }) => {
                    if (!active || !payload?.length) return null;
                    const pt = payload[0].payload as CurvePoint;
                    return (
                      <div className="rounded border border-[#334155] bg-[#090D16] px-2.5 py-1.5 text-[11px] font-mono tabular-nums shadow-lg">
                        <div className="font-semibold text-[#f1f5f9]">
                          {pt.label} · {pt.timestamp}
                        </div>
                        <div className="text-slate-300">
                          Equity: ${pt.equity.toLocaleString('en-US', { minimumFractionDigits: 2 })}
                        </div>
                        <div
                          className={
                            pt.cumulativePnl >= 0
                              ? 'text-[#34d399]'
                              : 'text-[#fb7185]'
                          }
                        >
                          Cum PnL: {fmtUsd(pt.cumulativePnl)}
                        </div>
                        <div className="text-slate-400">{pt.detail}</div>
                      </div>
                    );
                  }}
                />
                <Area
                  type="monotone"
                  dataKey={curveMetric === 'equity' ? 'equity' : 'cumulativePnl'}
                  stroke={strokeColor}
                  strokeWidth={2}
                  fill={`url(#${fillGradId})`}
                  dot={{ r: 2.5, fill: strokeColor, strokeWidth: 0 }}
                  activeDot={{ r: 4, fill: '#f1f5f9', stroke: strokeColor, strokeWidth: 1.5 }}
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Hard Limits Telemetry */}
        <div className="border-t border-[#334155]/70 pt-3 space-y-1.5 text-xs font-mono tabular-nums">
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Risk / Trade Cap</span>
            <span className="text-slate-200">
              {(risk.maxRiskPerTradePct * 100).toFixed(2)}% ($
              {(risk.equityUsd * risk.maxRiskPerTradePct).toFixed(2)})
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Daily / Max DD Cap</span>
            <span className="text-slate-200">
              2% ($
              {(risk.startingEquityUsd * risk.dailyLossLimitPct).toFixed(2)}) · 15% ($
              {(risk.startingEquityUsd * risk.maxDrawdownPct).toFixed(2)})
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Open / Session Trades</span>
            <span className="text-slate-200">
              {risk.openPositionCount}/{risk.maxConcurrentPositions} pos · {risk.tradesThisSession}/{risk.maxTradesPerSession} trades · {risk.consecutiveLosses}/{risk.consecutiveLossLockout} losses
            </span>
          </div>
        </div>

        {/* Active Positions */}
        <div className="border-t border-[#334155]/70 pt-3">
          <div className="text-[11px] font-medium text-slate-400 mb-1.5">
            Open Paper Positions
          </div>
          {positions.length === 0 ? (
            <div className="text-xs text-slate-500 font-mono">
              Flat — no open positions
            </div>
          ) : (
            <div className="space-y-1.5 font-mono text-xs tabular-nums">
              {positions.map((p) => (
                <div
                  key={p.position_id}
                  className="flex items-center justify-between rounded bg-[#090D16] px-2.5 py-1.5 border border-[#334155]"
                >
                  <div>
                    <span
                      className={
                        p.side === 'LONG' ? 'text-[#34d399]' : 'text-[#fb7185]'
                      }
                    >
                      {p.side}
                    </span>{' '}
                    <span className="text-[#f1f5f9] font-medium">{p.symbol}</span>{' '}
                    <span className="text-slate-400">×{p.quantity}</span>
                  </div>
                  <div
                    className={
                      p.unrealized_pnl_usd >= 0
                        ? 'text-[#34d399]'
                        : 'text-[#fb7185]'
                    }
                  >
                    {fmtUsd(p.unrealized_pnl_usd)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Controls */}
      <div className="border-t border-[#334155] p-3 space-y-2.5">
        {risk.killSwitchHalted ? (
          <div className="space-y-2">
            <div className="text-xs text-[#fb7185] font-mono">
              Halted: {risk.killSwitchReason ?? 'Emergency stop active'}
            </div>
            <div className="flex items-center gap-2">
              <input
                type="text"
                value={resetCode}
                onChange={(e) => setResetCode(e.target.value)}
                placeholder="Enter QUANT-RESET"
                className="flex-1 rounded border border-[#334155] bg-[#090D16] px-2.5 py-1.5 text-xs font-mono text-[#f1f5f9] focus:outline-none focus:border-[#38bdf8]"
              />
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleReset()}
                className="inline-flex items-center gap-1 rounded bg-[#34d399] px-3 py-1.5 text-xs font-semibold text-[#090D16] hover:bg-[#34d399]/90 cursor-pointer whitespace-nowrap"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset
              </button>
            </div>
            {resetError && (
              <div className="text-[11px] text-[#fb7185]">{resetError}</div>
            )}
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              disabled={positions.length === 0 || busy}
              onClick={async () => {
                setBusy(true);
                await onFlattenAll();
                setBusy(false);
              }}
              className="rounded border border-[#334155] bg-[#090D16] px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-amber-400/60 hover:text-amber-300 disabled:opacity-40 cursor-pointer whitespace-nowrap"
            >
              Emergency Flatten
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                await onTriggerKillSwitch();
                setBusy(false);
              }}
              className="inline-flex items-center justify-center gap-1.5 rounded bg-[#fb7185] px-3 py-1.5 text-xs font-semibold text-[#090D16] hover:bg-[#fb7185]/90 disabled:opacity-50 cursor-pointer whitespace-nowrap"
            >
              <AlertOctagon className="h-3.5 w-3.5" />
              Kill Switch
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
