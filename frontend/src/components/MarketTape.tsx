import { useMemo, useState } from 'react';
import { Search } from 'lucide-react';
import type {
  AdapterHealthStatus,
  MarketVenueId,
  QuotaEntry,
  TapeEntry,
} from '../types/desk.ts';

interface MarketTapeProps {
  tape: TapeEntry[];
  quota: QuotaEntry[];
  activeVenue: MarketVenueId;
  activeSymbol: string;
  onSelectInstrument: (venue: MarketVenueId, symbol: string) => void;
}

function fmtPrice(v: number): string {
  if (v <= 0) return '--';
  if (v >= 1000) {
    return v.toLocaleString('en-US', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }
  if (v >= 10) return v.toFixed(2);
  return v.toFixed(4);
}

const ADAPTER_CLASS: Record<AdapterHealthStatus, string> = {
  LIVE: 'text-[#34d399]',
  CACHED: 'text-[#38bdf8]',
  INSUFFICIENT: 'text-amber-300',
  OFFLINE: 'text-[#fb7185]',
};

type TapeScope = 'all' | 'nse_kenya' | 'crypto' | 'fx_metals' | 'us';

export function MarketTape({
  tape,
  quota,
  activeVenue,
  activeSymbol,
  onSelectInstrument,
}: MarketTapeProps) {
  const [scope, setScope] = useState<TapeScope>('all');
  const [search, setSearch] = useState('');

  const filteredTape = useMemo(() => {
    let base = tape;
    if (scope === 'nse_kenya') base = base.filter((t) => t.venue === 'nse_kenya');
    else if (scope === 'crypto')
      base = base.filter(
        (t) => t.venue === 'crypto_spot' || t.venue === 'crypto_perp',
      );
    else if (scope === 'fx_metals')
      base = base.filter((t) => t.venue === 'forex' || t.venue === 'metals');
    else if (scope === 'us')
      base = base.filter(
        (t) => t.venue === 'us_equities' || t.venue === 'us_indices',
      );
    const q = search.trim().toLowerCase();
    if (q) {
      base = base.filter(
        (t) =>
          t.symbol.toLowerCase().includes(q) ||
          t.name.toLowerCase().includes(q) ||
          t.venueLabel.toLowerCase().includes(q),
      );
    }
    return base;
  }, [tape, scope, search]);

  const nseCount = tape.filter((t) => t.venue === 'nse_kenya').length;

  return (
    <div className="space-y-4">
      {/* Quota Planner & API Health Bar */}
      <section className="rounded-lg border border-[#334155] bg-[#0F1624] overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#334155] px-4 py-2.5">
          <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
            API Quota Planner &amp; Adapter Health
          </h2>
          <span className="text-xs font-mono text-slate-400">
            SQLite WAL cache guard active · resets 00:00 UTC
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 divide-y sm:divide-y-0 sm:divide-x divide-[#334155]">
          {quota.map((q) => {
            const pct = Math.min(
              100,
              Math.round((q.callsUsed / Math.max(q.dailyLimit, 1)) * 100),
            );
            const isErr = q.lastStatus === 'ERROR' || q.lastStatus === 'UNCONFIGURED';
            return (
              <div key={q.provider} className="p-3 space-y-1.5 font-mono text-xs tabular-nums">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-[#f1f5f9]">{q.provider}</span>
                  <span
                    className={
                      isErr
                        ? 'text-[#fb7185]'
                        : q.lastStatus === 'OK'
                          ? 'text-[#34d399]'
                          : 'text-slate-400'
                    }
                  >
                    {q.lastStatus}
                  </span>
                </div>
                <div className="flex items-center justify-between text-[11px] text-slate-400">
                  <span>
                    {q.callsUsed} / {q.dailyLimit} calls
                  </span>
                  <span>{pct}%</span>
                </div>
                <div className="h-1 w-full rounded bg-[#090D16] overflow-hidden">
                  <div
                    className={`h-full ${isErr ? 'bg-[#fb7185]' : 'bg-[#38bdf8]'}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
                {q.lastError && (
                  <div
                    className="text-[11px] text-[#fb7185] truncate"
                    title={q.lastError}
                  >
                    {q.lastError}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* Multi-Venue Table */}
      <section className="rounded-lg border border-[#334155] bg-[#0F1624] overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#334155] px-4 py-3">
          <div>
            <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
              Multi-Venue Market Tape
            </h2>
            <p className="text-xs text-slate-400">
              Full dynamic exchange board ({nseCount} NSE equities + global assets) — click any row to focus chart
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter symbol or name..."
                className="pl-8 pr-3 py-1 w-44 rounded border border-[#334155] bg-[#090D16] text-xs text-[#f1f5f9] placeholder:text-slate-500 focus:outline-none focus:border-[#38bdf8]"
              />
            </div>

            <div className="flex items-center gap-1">
              {(
                [
                  { id: 'all', label: `All (${tape.length})` },
                  { id: 'nse_kenya', label: `NSE (${nseCount})` },
                  { id: 'crypto', label: 'Crypto' },
                  { id: 'fx_metals', label: 'FX/Metals' },
                  { id: 'us', label: 'US' },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setScope(tab.id)}
                  className={`px-2 py-1 rounded border text-[11px] font-medium cursor-pointer transition-colors ${
                    scope === tab.id
                      ? 'border-[#38bdf8] bg-[#38bdf8]/15 text-[#38bdf8]'
                      : 'border-[#334155] bg-[#090D16] text-slate-400 hover:text-[#f1f5f9]'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="overflow-x-auto max-h-[560px] overflow-y-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead className="sticky top-0 bg-[#090D16] border-b border-[#334155] text-slate-400 font-medium">
              <tr>
                <th className="px-4 py-2.5">Venue</th>
                <th className="px-4 py-2.5">Symbol</th>
                <th className="px-4 py-2.5">Session</th>
                <th className="px-4 py-2.5">Adapter</th>
                <th className="px-4 py-2.5 text-right">Last Price</th>
                <th className="px-4 py-2.5 text-right">Change</th>
                <th className="px-4 py-2.5 text-right">Bid / Ask</th>
                <th className="px-4 py-2.5 text-right">Spread</th>
                <th className="px-4 py-2.5 text-right">Bars</th>
                <th className="px-4 py-2.5">Eligibility</th>
                <th className="px-4 py-2.5">Data Source</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#334155]/60 font-mono tabular-nums">
              {filteredTape.map((row) => {
                const isSelected =
                  row.venue === activeVenue && row.symbol === activeSymbol;
                return (
                  <tr
                    key={`${row.venue}-${row.symbol}`}
                    onClick={() => onSelectInstrument(row.venue, row.symbol)}
                    className={`cursor-pointer transition-colors ${
                      isSelected ? 'bg-[#38bdf8]/10' : 'hover:bg-[#090D16]/60'
                    }`}
                  >
                    <td className="px-4 py-2 font-sans text-slate-200 whitespace-nowrap">
                      {row.venueLabel}
                    </td>
                    <td className="px-4 py-2 whitespace-nowrap">
                      <div className="font-semibold text-[#f1f5f9]">{row.symbol}</div>
                      <div className="font-sans text-[10px] text-slate-500 truncate max-w-[160px]">
                        {row.name}
                      </div>
                    </td>
                    <td className="px-4 py-2 whitespace-nowrap">
                      <span
                        title={row.sessionReason ?? row.sessionWindow}
                        className={`inline-block rounded border px-1.5 py-0.5 text-[10px] font-semibold tracking-wide ${
                          (row.sessionBadge ?? (row.sessionState === 'OPEN' ? 'LIVE' : 'CLOSED')) === 'LIVE'
                            ? 'border-[#34d399]/50 bg-[#34d399]/10 text-[#34d399]'
                            : row.sessionBadge === 'NO_FEED'
                              ? 'border-amber-500/50 bg-amber-500/10 text-amber-300'
                              : 'border-slate-600/60 bg-slate-800/70 text-slate-400'
                        }`}
                      >
                        {row.sessionBadge ?? (row.sessionState === 'OPEN' ? 'LIVE' : 'CLOSED')}
                      </span>
                    </td>
                    <td
                      className={`px-4 py-2 whitespace-nowrap font-semibold ${
                        ADAPTER_CLASS[row.adapterStatus]
                      }`}
                    >
                      {row.adapterStatus}
                    </td>
                    <td className="px-4 py-2 text-right text-[#f1f5f9]">
                      {fmtPrice(row.lastPrice)}
                    </td>
                    <td
                      className={`px-4 py-2 text-right ${
                        row.lastPrice <= 0
                          ? 'text-slate-500'
                          : row.changePct >= 0
                            ? 'text-[#34d399]'
                            : 'text-[#fb7185]'
                      }`}
                    >
                      {row.lastPrice <= 0
                        ? '--'
                        : `${row.changePct >= 0 ? '+' : ''}${row.changePct.toFixed(2)}%`}
                    </td>
                    <td className="px-4 py-2 text-right text-slate-300 whitespace-nowrap">
                      {row.lastPrice <= 0
                        ? '-- / --'
                        : `${fmtPrice(row.bid)} / ${fmtPrice(row.ask)}`}
                    </td>
                    <td className="px-4 py-2 text-right text-[#38bdf8]">
                      {row.lastPrice <= 0 ? '--' : `${row.spreadBps.toFixed(1)} bps`}
                    </td>
                    <td className="px-4 py-2 text-right text-slate-300">
                      {row.barCount}
                    </td>
                    <td
                      className={`px-4 py-2 max-w-[230px] truncate ${
                        row.eligible ? 'text-[#34d399]' : 'text-[#fb7185]'
                      }`}
                      title={row.eligibilityReason}
                    >
                      {row.eligible ? 'ELIGIBLE' : row.eligibilityReason}
                    </td>
                    <td className="px-4 py-2 font-sans text-slate-400 whitespace-nowrap">
                      {row.source}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
