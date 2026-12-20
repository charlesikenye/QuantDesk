import { useState } from 'react';
import type {
  BracketState,
  EntryMonitorState,
  MarketVenueId,
  PelosiContext,
  TimeMachineResult,
} from '../types/desk.ts';

interface TacticalHuntPanelProps {
  activeVenue: MarketVenueId;
  activeSymbol: string;
  pelosiContext?: PelosiContext | null;
  timeMachine?: TimeMachineResult | null;
  entryMonitor?: EntryMonitorState | null;
  bracketState?: BracketState | null;
  onRunTimeMachine: (side: 'LONG' | 'SHORT') => Promise<void>;
  onRefreshPelosi: () => Promise<void>;
}

function fmtPrice(v: number | null | undefined): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—';
  if (v >= 1000) return v.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (v >= 10) return v.toFixed(2);
  return v.toFixed(4);
}

export function TacticalHuntPanel({
  activeSymbol,
  pelosiContext = null,
  timeMachine = null,
  entryMonitor = null,
  bracketState = null,
  onRunTimeMachine,
  onRefreshPelosi,
}: TacticalHuntPanelProps) {
  const [runningSim, setRunningSim] = useState(false);
  const [refreshingPelosi, setRefreshingPelosi] = useState(false);

  const handleSim = async (side: 'LONG' | 'SHORT') => {
    setRunningSim(true);
    try {
      await onRunTimeMachine(side);
    } finally {
      setRunningSim(false);
    }
  };

  const handlePelosi = async () => {
    setRefreshingPelosi(true);
    try {
      await onRefreshPelosi();
    } finally {
      setRefreshingPelosi(false);
    }
  };

  const tmPct = timeMachine?.progressPct ?? 0;
  const tmPass = Boolean(timeMachine?.passedGate);
  const bracketActive =
    bracketState &&
    bracketState.lifecycle !== 'IDLE' &&
    bracketState.tradeId;

  return (
    <section className="rounded-lg border border-[#334155] bg-[#0F1624] overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#334155] px-4 py-2.5">
        <div className="flex items-center gap-2.5">
          <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
            Tactical Hunt Agents
          </h2>
          <span className="text-[11px] font-mono text-slate-400">
            entry · exit · timemachine (10K MC) · pelosi
          </span>
        </div>

        {activeSymbol && (
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={runningSim}
              onClick={() => void handleSim('LONG')}
              className="rounded border border-[#38bdf8]/60 bg-[#38bdf8]/10 px-2.5 py-1 text-[10px] font-mono font-semibold text-[#38bdf8] hover:bg-[#38bdf8]/20 disabled:opacity-50 cursor-pointer"
            >
              {runningSim ? 'Simulating...' : `Run 10K MC · ${activeSymbol}`}
            </button>
            <button
              type="button"
              disabled={refreshingPelosi}
              onClick={() => void handlePelosi()}
              className="rounded border border-[#334155] bg-[#090D16] px-2.5 py-1 text-[10px] font-mono text-slate-300 hover:border-slate-500 disabled:opacity-50 cursor-pointer"
            >
              {refreshingPelosi ? 'Checking...' : 'Check Filings'}
            </button>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 divide-y md:divide-y-0 md:divide-x divide-[#334155]/70">
        {/* 1. TIMEMACHINE */}
        <div className="p-3 space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="font-mono text-[10px] font-semibold text-[#38bdf8]">
              TIMEMACHINE · 10,000 MC
            </span>
            <span
              className={`font-mono text-[10px] font-semibold ${
                !timeMachine
                  ? 'text-slate-500'
                  : timeMachine.status === 'RUNNING'
                    ? 'text-amber-300'
                    : tmPass
                      ? 'text-[#34d399]'
                      : 'text-[#fb7185]'
              }`}
            >
              {!timeMachine
                ? 'IDLE'
                : timeMachine.status === 'RUNNING'
                  ? `RUN ${tmPct}%`
                  : timeMachine.status === 'INSUFFICIENT_BARS'
                    ? 'LOW BARS'
                    : tmPass
                      ? 'GATE PASS'
                      : 'GATE HOLD'}
            </span>
          </div>

          <div className="h-1.5 w-full rounded bg-[#090D16] overflow-hidden border border-[#334155]/60">
            <div
              className={`h-full transition-all duration-200 ${
                timeMachine?.status === 'RUNNING'
                  ? 'bg-[#38bdf8]'
                  : tmPass
                    ? 'bg-[#34d399]'
                    : 'bg-[#fb7185]'
              }`}
              style={{ width: `${Math.min(100, Math.max(0, tmPct))}%` }}
            />
          </div>

          <div className="grid grid-cols-2 gap-x-3 gap-y-1 font-mono text-[11px] tabular-nums">
            <span className="text-slate-400">
              Conf{' '}
              <strong className={tmPass ? 'text-[#34d399]' : 'text-[#f1f5f9]'}>
                {timeMachine ? `${timeMachine.simConfidence}%` : '—'}
              </strong>
            </span>
            <span className="text-slate-400">
              Win{' '}
              <strong className="text-[#f1f5f9]">
                {timeMachine ? `${timeMachine.winRatePct}%` : '—'}
              </strong>
            </span>
            <span className="text-slate-400">
              ExpR{' '}
              <strong
                className={
                  timeMachine && timeMachine.expectedR >= 0
                    ? 'text-[#34d399]'
                    : 'text-[#fb7185]'
                }
              >
                {timeMachine
                  ? `${timeMachine.expectedR >= 0 ? '+' : ''}${timeMachine.expectedR.toFixed(2)}R`
                  : '—'}
              </strong>
            </span>
            <span className="text-slate-400">
              P95 DD{' '}
              <strong className="text-amber-300">
                {timeMachine ? `${timeMachine.p95DrawdownPct}%` : '—'}
              </strong>
            </span>
          </div>
          <div className="text-[10px] font-mono text-slate-500 truncate">
            {timeMachine
              ? `${timeMachine.symbol} · Req ≥${timeMachine.requiredMinConfidence}% · ${timeMachine.sampleBars} bars`
              : 'Coordinator requires simConfidence ≥55% before EXECUTING.'}
          </div>
        </div>

        {/* 2. ENTRY MONITOR */}
        <div className="p-3 space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="font-mono text-[10px] font-semibold text-[#34d399]">
              ENTRY · BAR MONITOR
            </span>
            <span
              className={`font-mono text-[10px] font-semibold ${
                entryMonitor?.status === 'ENTRY_READY'
                  ? 'text-[#34d399]'
                  : entryMonitor?.status === 'WATCHING'
                    ? 'text-amber-300'
                    : 'text-slate-500'
              }`}
            >
              {entryMonitor?.status ?? 'IDLE'}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-1 font-mono text-[10px]">
            <span className={entryMonitor?.vwapReclaimed ? 'text-[#34d399]' : 'text-slate-500'}>
              {entryMonitor?.vwapReclaimed ? '●' : '○'} VWAP Reclaim
            </span>
            <span className={entryMonitor?.almaAligned ? 'text-[#34d399]' : 'text-slate-500'}>
              {entryMonitor?.almaAligned ? '●' : '○'} ALMA Align
            </span>
            <span className={entryMonitor?.stochConfirmed ? 'text-[#34d399]' : 'text-slate-500'}>
              {entryMonitor?.stochConfirmed ? '●' : '○'} Stoch Exit
            </span>
            <span className={entryMonitor?.spreadOk ? 'text-[#34d399]' : 'text-slate-500'}>
              {entryMonitor?.spreadOk ? '●' : '○'} Spread OK
            </span>
          </div>

          <div className="text-[10px] font-mono text-slate-300 line-clamp-2">
            {entryMonitor?.reason ?? 'Standing by for a cleared Tier 3 Active File.'}
          </div>
        </div>

        {/* 3. EXIT BRACKET MANAGER */}
        <div className="p-3 space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="font-mono text-[10px] font-semibold text-[#fb7185]">
              EXIT · TRADEMANAGER
            </span>
            <span
              className={`font-mono text-[10px] font-semibold ${
                bracketState?.lifecycle === 'TP_HIT' || bracketState?.lifecycle === 'TRAILING'
                  ? 'text-[#34d399]'
                  : bracketState?.lifecycle === 'SL_HIT'
                    ? 'text-[#fb7185]'
                    : bracketState?.lifecycle === 'ACTIVE'
                      ? 'text-[#38bdf8]'
                      : 'text-slate-500'
              }`}
            >
              {bracketState?.lifecycle ?? 'IDLE'}
            </span>
          </div>

          {bracketActive ? (
            <div className="grid grid-cols-2 gap-x-3 gap-y-1 font-mono text-[11px] tabular-nums">
              <span className="text-slate-400">
                ID <strong className="text-[#f1f5f9]">{bracketState.tradeId}</strong>
              </span>
              <span className="text-slate-400">
                R{' '}
                <strong
                  className={bracketState.rMultiple >= 0 ? 'text-[#34d399]' : 'text-[#fb7185]'}
                >
                  {bracketState.rMultiple >= 0 ? '+' : ''}{bracketState.rMultiple}R
                </strong>
              </span>
              <span className="text-[#fb7185]">
                SL {fmtPrice(bracketState.trailingStopPrice ?? bracketState.stopPrice)}
              </span>
              <span className="text-[#34d399]">
                TP {fmtPrice(bracketState.targetPrice)}
              </span>
            </div>
          ) : (
            <div className="text-[11px] font-mono text-slate-400">
              No active trade bracket.
            </div>
          )}

          <div className="text-[10px] font-mono text-slate-500 truncate">
            {bracketState?.lastAction ?? 'Auto-trails stop to breakeven at +1.0R.'}
          </div>
        </div>

        {/* 4. PELOSI CONTEXTUAL INTELLIGENCE */}
        <div className="p-3 space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="font-mono text-[10px] font-semibold text-amber-300">
              PELOSI · CONGRESS FLOW
            </span>
            <span
              className={`font-mono text-[10px] font-semibold ${
                pelosiContext?.bias === 'BULLISH'
                  ? 'text-[#34d399]'
                  : pelosiContext?.bias === 'BEARISH'
                    ? 'text-[#fb7185]'
                    : 'text-slate-500'
              }`}
            >
              {pelosiContext
                ? pelosiContext.status === 'MATCHED'
                  ? `${pelosiContext.bias} (${pelosiContext.weightDelta >= 0 ? '+' : ''}${pelosiContext.weightDelta})`
                  : pelosiContext.status
                : 'IDLE'}
            </span>
          </div>

          <div className="flex items-center gap-3 font-mono text-[11px] tabular-nums text-slate-400">
            <span>
              Filings <strong className="text-[#f1f5f9]">{pelosiContext?.tradeCount ?? 0}</strong>
            </span>
            <span className="text-[#34d399]">
              Buy {pelosiContext?.purchaseCount ?? 0}
            </span>
            <span className="text-[#fb7185]">
              Sell {pelosiContext?.saleCount ?? 0}
            </span>
          </div>

          <div className="text-[10px] font-mono text-slate-300 line-clamp-2">
            {pelosiContext?.summary ?? 'Feeds CRAWLERNEWS context weighting for US equities.'}
          </div>
        </div>
      </div>
    </section>
  );
}
