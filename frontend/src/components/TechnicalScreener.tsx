import { useCallback, useEffect, useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, RefreshCw, Search } from 'lucide-react';
import type { MarketVenueId, ScreenerRating, ScreenerRow } from '../types/desk.ts';

interface TechnicalScreenerProps {
  activeSymbol: string;
  activeInterval: string;
  onSelectInstrument: (
    venue: MarketVenueId,
    symbol: string,
    interval: string,
  ) => void;
}

type ScreenerFilter =
  | 'all'
  | 'executable'
  | 'buy'
  | 'sell'
  | 'stoch_hold'
  | 'live_only'
  | 'high_vol';

type VenueScope = 'all' | 'nse_kenya' | 'crypto' | 'fx_metals' | 'us';

type SortKey =
  | 'globalScore'
  | 'rvol'
  | 'conviction'
  | 'estimatedRR'
  | 'rating'
  | 'changePct'
  | 'turnoverUsd'
  | 'symbol';

const RATING_RANK: Record<ScreenerRating, number> = {
  'Strong Buy': 7,
  Buy: 6,
  Neutral: 5,
  Sell: 4,
  'Strong Sell': 3,
  CLOSED: 2,
  NO_FEED: 1,
};

const TIMEFRAMES = ['5m', '15m', '1h', '4h', '1d'];

function fmtPrice(v: number): string {
  if (v <= 0) return '—';
  if (v >= 1000) {
    return v.toLocaleString('en-US', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }
  if (v >= 10) return v.toFixed(2);
  return v.toFixed(4);
}

function fmtTurnover(v?: number): string {
  if (!v || v <= 0) return '—';
  if (v >= 1_000_000) return `$${(v / 1_000_000).toFixed(2)}M`;
  if (v >= 1_000) return `$${(v / 1_000).toFixed(1)}K`;
  return `$${v.toFixed(0)}`;
}

function ratingColor(rating: ScreenerRating): string {
  if (rating === 'Strong Buy' || rating === 'Buy') return 'text-[#34d399]';
  if (rating === 'Strong Sell' || rating === 'Sell') return 'text-[#fb7185]';
  if (rating === 'NO_FEED') return 'text-amber-400';
  if (rating === 'CLOSED') return 'text-slate-500';
  return 'text-slate-400';
}

function sessionBadgeStyle(badge?: 'LIVE' | 'CLOSED' | 'NO_FEED'): {
  label: string;
  cls: string;
} {
  if (badge === 'LIVE') {
    return {
      label: 'LIVE',
      cls: 'border-[#34d399]/50 bg-[#34d399]/10 text-[#34d399]',
    };
  }
  if (badge === 'NO_FEED') {
    return {
      label: 'NO_FEED',
      cls: 'border-amber-500/50 bg-amber-500/10 text-amber-300',
    };
  }
  return {
    label: 'CLOSED',
    cls: 'border-slate-600/60 bg-slate-800/70 text-slate-400',
  };
}

export function TechnicalScreener({
  activeSymbol,
  activeInterval,
  onSelectInstrument,
}: TechnicalScreenerProps) {
  const [timeframe, setTimeframe] = useState<string>(
    TIMEFRAMES.includes(activeInterval) ? activeInterval : '15m',
  );
  const [filter, setFilter] = useState<ScreenerFilter>('all');
  const [venueScope, setVenueScope] = useState<VenueScope>('all');
  const [search, setSearch] = useState('');
  const [sortKey, setSortKey] = useState<SortKey>('globalScore');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [rows, setRows] = useState<ScreenerRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [updatedUtc, setUpdatedUtc] = useState<string | null>(null);
  const [totalUniverse, setTotalUniverse] = useState<number>(0);
  const [maxScreenerUniverse, setMaxScreenerUniverse] = useState<number>(500);
  const [capApplied, setCapApplied] = useState<boolean>(false);

  const loadScreener = useCallback(async (tf: string, force = false) => {
    if (force) setRefreshing(true);
    else setLoading(true);
    try {
      const res = await fetch(
        `/api/screener?interval=${encodeURIComponent(tf)}&refresh=${force ? '1' : '0'}`,
      );
      if (!res.ok) return;
      const json = (await res.json()) as {
        rows: ScreenerRow[];
        updatedUtc?: string;
        totalUniverse?: number;
        maxScreenerUniverse?: number;
        capApplied?: boolean;
      };
      if (Array.isArray(json.rows)) {
        setRows(json.rows);
        setUpdatedUtc(json.updatedUtc ?? new Date().toISOString());
        setTotalUniverse(json.totalUniverse ?? json.rows.length);
        setMaxScreenerUniverse(json.maxScreenerUniverse ?? 500);
        setCapApplied(Boolean(json.capApplied));
      }
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadScreener(timeframe, false);
  }, [timeframe, loadScreener]);

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortDir((d) => (d === 'desc' ? 'asc' : 'desc'));
    } else {
      setSortKey(key);
      setSortDir(key === 'symbol' ? 'asc' : 'desc');
    }
  };

  const venueCounts = useMemo(() => {
    return {
      all: rows.length,
      nse_kenya: rows.filter((r) => r.venue === 'nse_kenya').length,
      crypto: rows.filter(
        (r) => r.venue === 'crypto_spot' || r.venue === 'crypto_perp',
      ).length,
      fx_metals: rows.filter((r) => r.venue === 'forex' || r.venue === 'metals')
        .length,
      us: rows.filter(
        (r) => r.venue === 'us_equities' || r.venue === 'us_indices',
      ).length,
    };
  }, [rows]);

  const scopedRows = useMemo(() => {
    let base = rows;
    if (venueScope === 'nse_kenya') {
      base = base.filter((r) => r.venue === 'nse_kenya');
    } else if (venueScope === 'crypto') {
      base = base.filter(
        (r) => r.venue === 'crypto_spot' || r.venue === 'crypto_perp',
      );
    } else if (venueScope === 'fx_metals') {
      base = base.filter((r) => r.venue === 'forex' || r.venue === 'metals');
    } else if (venueScope === 'us') {
      base = base.filter(
        (r) => r.venue === 'us_equities' || r.venue === 'us_indices',
      );
    }

    const q = search.trim().toLowerCase();
    if (q) {
      base = base.filter(
        (r) =>
          r.symbol.toLowerCase().includes(q) ||
          r.name.toLowerCase().includes(q) ||
          (r.sector ?? '').toLowerCase().includes(q) ||
          r.venueLabel.toLowerCase().includes(q),
      );
    }
    return base;
  }, [rows, venueScope, search]);

  const counts = useMemo(() => {
    return {
      all: scopedRows.length,
      executable: scopedRows.filter((r) => Boolean(r.executable)).length,
      buy: scopedRows.filter(
        (r) => r.rating === 'Buy' || r.rating === 'Strong Buy',
      ).length,
      sell: scopedRows.filter(
        (r) => r.rating === 'Sell' || r.rating === 'Strong Sell',
      ).length,
      stoch_hold: scopedRows.filter((r) => Boolean(r.stochastic?.dontEnterYet)).length,
      live_only: scopedRows.filter((r) => r.sessionBadge === 'LIVE').length,
      high_vol: scopedRows.filter((r) => r.rvol > 1.2).length,
    };
  }, [scopedRows]);

  const displayRows = useMemo(() => {
    let base = scopedRows;
    switch (filter) {
      case 'executable':
        base = base.filter((r) => Boolean(r.executable));
        break;
      case 'buy':
        base = base.filter(
          (r) => r.rating === 'Buy' || r.rating === 'Strong Buy',
        );
        break;
      case 'sell':
        base = base.filter(
          (r) => r.rating === 'Sell' || r.rating === 'Strong Sell',
        );
        break;
      case 'stoch_hold':
        base = base.filter((r) => Boolean(r.stochastic?.dontEnterYet));
        break;
      case 'live_only':
        base = base.filter((r) => r.sessionBadge === 'LIVE');
        break;
      case 'high_vol':
        base = base.filter((r) => r.rvol > 1.2).length ? base.filter((r) => r.rvol > 1.2) : [];
        break;
      default:
        break;
    }

    const mult = sortDir === 'desc' ? -1 : 1;
    return [...base].sort((a, b) => {
      if (sortKey === 'symbol') return a.symbol.localeCompare(b.symbol) * mult;
      if (sortKey === 'rating') {
        return (RATING_RANK[a.rating] - RATING_RANK[b.rating]) * mult;
      }
      const av =
        sortKey === 'globalScore'
          ? (a.globalScore ?? 0)
          : sortKey === 'turnoverUsd'
            ? (a.turnoverUsd ?? 0)
            : sortKey === 'estimatedRR'
              ? (a.estimatedRR ?? 0)
              : a[sortKey];
      const bv =
        sortKey === 'globalScore'
          ? (b.globalScore ?? 0)
          : sortKey === 'turnoverUsd'
            ? (b.turnoverUsd ?? 0)
            : sortKey === 'estimatedRR'
              ? (b.estimatedRR ?? 0)
              : b[sortKey];
      return (av - bv) * mult;
    });
  }, [scopedRows, filter, sortKey, sortDir]);

  const renderSortHeader = (
    key: SortKey,
    label: string,
    align: 'left' | 'right' = 'right',
  ) => {
    const active = sortKey === key;
    return (
      <th
        className={`px-3 py-2.5 cursor-pointer select-none whitespace-nowrap hover:text-[#f1f5f9] ${
          align === 'right' ? 'text-right' : 'text-left'
        }`}
        onClick={() => toggleSort(key)}
      >
        <span
          className={`inline-flex items-center gap-1 ${
            align === 'right' ? 'justify-end' : ''
          } ${active ? 'text-[#38bdf8]' : ''}`}
        >
          {label}
          {active &&
            (sortDir === 'desc' ? (
              <ArrowDown className="h-3 w-3" />
            ) : (
              <ArrowUp className="h-3 w-3" />
            ))}
        </span>
      </th>
    );
  };

  const venueTabs: Array<{ id: VenueScope; label: string }> = [
    { id: 'all', label: `All Global (${venueCounts.all})` },
    { id: 'nse_kenya', label: `NSE Kenya (${venueCounts.nse_kenya})` },
    { id: 'crypto', label: `Crypto (${venueCounts.crypto})` },
    { id: 'fx_metals', label: `Forex & Metals (${venueCounts.fx_metals})` },
    { id: 'us', label: `US Equities & ETF (${venueCounts.us})` },
  ];

  const filterButtons: Array<{ id: ScreenerFilter; label: string }> = [
    { id: 'all', label: `All (${counts.all})` },
    { id: 'executable', label: `Executable (${counts.executable})` },
    { id: 'live_only', label: `LIVE (${counts.live_only})` },
    { id: 'buy', label: `Buy (${counts.buy})` },
    { id: 'sell', label: `Sell (${counts.sell})` },
    { id: 'stoch_hold', label: `Stoch Hold (${counts.stoch_hold})` },
    { id: 'high_vol', label: `RVOL > 1.2x (${counts.high_vol})` },
  ];

  return (
    <section className="rounded-lg border border-[#334155] bg-[#0F1624] overflow-hidden">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#334155] px-4 py-3">
        <div>
          <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
            All-Exchange Session-Aware Technical Screener
          </h2>
          <p className="text-xs text-slate-400">
            Single source of truth with 8-agent desk · Stochastic(14,3,3) reversal filter · Strong Buy/Sell = 100% executable (LIVE + Exit-Cross + R:R ≥ 1.75)
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative">
            <Search className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search ticker, company, sector..."
              className="pl-8 pr-3 py-1.5 w-52 rounded border border-[#334155] bg-[#090D16] text-xs text-[#f1f5f9] placeholder:text-slate-500 focus:outline-none focus:border-[#38bdf8]"
            />
          </div>

          <div className="flex items-center gap-0.5 rounded border border-[#334155] bg-[#090D16] p-0.5">
            {TIMEFRAMES.map((tf) => (
              <button
                key={tf}
                type="button"
                onClick={() => setTimeframe(tf)}
                className={`px-2 py-1 text-xs font-mono rounded-sm transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  timeframe === tf
                    ? 'bg-[#38bdf8] text-[#090D16] font-semibold'
                    : 'text-slate-400 hover:text-[#f1f5f9]'
                }`}
              >
                {tf}
              </button>
            ))}
          </div>

          <button
            type="button"
            disabled={refreshing}
            onClick={() => void loadScreener(timeframe, true)}
            className="inline-flex items-center gap-1.5 rounded border border-[#334155] bg-[#090D16] px-3 py-1.5 text-xs font-medium text-[#f1f5f9] hover:border-[#38bdf8]/60 hover:text-[#38bdf8] disabled:opacity-50 whitespace-nowrap shrink-0 cursor-pointer"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`}
            />
            {refreshing ? 'Syncing...' : 'Refresh'}
          </button>

          <span className="text-xs font-mono tabular-nums text-slate-400 whitespace-nowrap">
            {displayRows.length}/{rows.length} rows
            {capApplied && totalUniverse > rows.length
              ? ` · cap ${maxScreenerUniverse} of ${totalUniverse}`
              : totalUniverse > 0
                ? ` · ${totalUniverse} universe`
                : ''}
            {updatedUtc ? ` · ${new Date(updatedUtc).toLocaleTimeString()}` : ''}
          </span>
        </div>
      </div>

      {/* Venue Scope Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#334155] bg-[#090D16]/75 px-4 py-2">
        <div className="flex flex-wrap items-center gap-1.5">
          {venueTabs.map((vt) => (
            <button
              key={vt.id}
              type="button"
              onClick={() => setVenueScope(vt.id)}
              className={`px-2.5 py-1 rounded border text-xs font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                venueScope === vt.id
                  ? 'border-[#34d399] bg-[#34d399]/15 text-[#34d399]'
                  : 'border-[#334155] bg-[#0F1624] text-slate-400 hover:text-[#f1f5f9]'
              }`}
            >
              {vt.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {filterButtons.map((btn) => (
            <button
              key={btn.id}
              type="button"
              onClick={() => setFilter(btn.id)}
              className={`px-2 py-1 rounded border text-[11px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                filter === btn.id
                  ? 'border-[#38bdf8] bg-[#38bdf8]/15 text-[#38bdf8]'
                  : 'border-[#334155] bg-[#0F1624] text-slate-400 hover:text-[#f1f5f9]'
              }`}
            >
              {btn.label}
            </button>
          ))}
        </div>
      </div>

      {/* Global Table */}
      <div className="overflow-x-auto max-h-[600px] overflow-y-auto">
        {loading && rows.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-400">
            Scanning full NSE Kenya board and global markets...
          </div>
        ) : displayRows.length === 0 ? (
          <div className="p-8 text-center space-y-2">
            <div className="text-xs text-slate-300">
              No instruments match the current filter or search query.
            </div>
            <button
              type="button"
              onClick={() => {
                setFilter('all');
                setVenueScope('all');
                setSearch('');
              }}
              className="rounded border border-[#334155] bg-[#090D16] px-3 py-1 text-xs text-[#38bdf8] cursor-pointer"
            >
              Reset Filters
            </button>
          </div>
        ) : (
          <table className="w-full text-left text-xs border-collapse">
            <thead className="sticky top-0 z-10 bg-[#090D16] border-b border-[#334155] text-slate-400 font-medium">
              <tr>
                {renderSortHeader('globalScore', 'Score')}
                {renderSortHeader('symbol', 'Symbol', 'left')}
                <th className="px-3 py-2.5 whitespace-nowrap">Session</th>
                <th className="px-3 py-2.5 whitespace-nowrap">Venue / Sector</th>
                <th className="px-3 py-2.5 text-right whitespace-nowrap">Last Price</th>
                {renderSortHeader('changePct', 'Change')}
                <th className="px-3 py-2.5 text-right whitespace-nowrap">RSI(14)</th>
                <th className="px-3 py-2.5 whitespace-nowrap">Stoch(14,3,3)</th>
                {renderSortHeader('rvol', 'RVOL')}
                {renderSortHeader('estimatedRR', 'Net R:R')}
                {renderSortHeader('turnoverUsd', 'Turnover')}
                {renderSortHeader('conviction', 'Conv')}
                {renderSortHeader('rating', 'Rating', 'left')}
              </tr>
            </thead>
            <tbody className="divide-y divide-[#334155]/60 font-mono tabular-nums">
              {displayRows.map((r) => {
                const isSelected = activeSymbol === r.symbol;
                const noBars = r.barCount === 0;
                const hasQuote = r.lastPrice > 0;
                const gs = r.globalScore ?? 0;
                const sb = sessionBadgeStyle(
                  r.sessionBadge ?? (!hasQuote && noBars ? 'NO_FEED' : r.sessionState === 'OPEN' ? 'LIVE' : 'CLOSED'),
                );
                const st = r.stochastic;
                const stochText = !st || st.zone === 'INSUFFICIENT'
                  ? '—'
                  : `${st.k.toFixed(0)}/${st.d.toFixed(0)}`;
                const stochTone = !st || st.zone === 'INSUFFICIENT'
                  ? 'text-slate-500'
                  : st.signal === 'BULLISH_EXIT_CROSS'
                    ? 'text-[#34d399] font-semibold'
                    : st.signal === 'BEARISH_EXIT_CROSS'
                      ? 'text-[#fb7185] font-semibold'
                      : st.dontEnterYet
                        ? 'text-amber-300 font-semibold'
                        : 'text-slate-300';
                const stochLabel = !st || st.zone === 'INSUFFICIENT'
                  ? 'NO_DATA'
                  : st.signal === 'BULLISH_EXIT_CROSS'
                    ? 'EXIT ↑'
                    : st.signal === 'BEARISH_EXIT_CROSS'
                      ? 'EXIT ↓'
                      : st.signal === 'PINNED_OVERBOUGHT'
                        ? 'HOLD >80'
                        : st.signal === 'PINNED_OVERSOLD'
                          ? 'HOLD <20'
                          : st.signal === 'EARLY_BULL'
                            ? 'EARLY ↑'
                            : st.signal === 'EARLY_BEAR'
                              ? 'EARLY ↓'
                              : 'WAIT';

                return (
                  <tr
                    key={`${r.venue}-${r.symbol}`}
                    title={r.vetoReason ?? `${r.rating} · Ready for ChiefLead execution`}
                    onClick={() => onSelectInstrument(r.venue, r.symbol, timeframe)}
                    className={`cursor-pointer transition-colors ${
                      isSelected ? 'bg-[#38bdf8]/10' : 'hover:bg-[#090D16]/60'
                    }`}
                  >
                    <td
                      className={`px-3 py-2 text-right font-semibold ${
                        noBars
                          ? 'text-slate-500'
                          : gs >= 65
                            ? 'text-[#34d399]'
                            : gs >= 45
                              ? 'text-[#38bdf8]'
                              : 'text-slate-300'
                      }`}
                    >
                      {noBars ? '—' : `${gs.toFixed(1)}%`}
                    </td>
                    <td className="px-3 py-2 whitespace-nowrap">
                      <div className="font-semibold text-[#f1f5f9]">{r.symbol}</div>
                      <div className="font-sans text-[11px] text-slate-400 truncate max-w-[165px]">
                        {r.name}
                      </div>
                    </td>
                    <td className="px-3 py-2 whitespace-nowrap">
                      <span
                        className={`inline-block rounded border px-1.5 py-0.5 text-[10px] font-semibold tracking-wide ${sb.cls}`}
                        title={r.sessionReason ?? r.sessionWindow}
                      >
                        {sb.label}
                      </span>
                    </td>
                    <td className="px-3 py-2 font-sans text-slate-300 whitespace-nowrap">
                      <div>{r.venueLabel}</div>
                      {r.sector && (
                        <div className="text-[11px] text-slate-500 truncate max-w-[130px]">
                          {r.sector}
                        </div>
                      )}
                    </td>
                    <td className="px-3 py-2 text-right text-[#f1f5f9] font-semibold">
                      {fmtPrice(r.lastPrice)}
                    </td>
                    <td
                      className={`px-3 py-2 text-right font-semibold ${
                        !hasQuote
                          ? 'text-slate-500'
                          : r.changePct >= 0
                            ? 'text-[#34d399]'
                            : 'text-[#fb7185]'
                      }`}
                    >
                      {!hasQuote
                        ? '—'
                        : `${r.changePct >= 0 ? '+' : ''}${r.changePct.toFixed(2)}%`}
                    </td>
                    <td
                      className={`px-3 py-2 text-right ${
                        noBars || r.rsi14 === null
                          ? 'text-slate-500'
                          : r.rsi14 < 30
                            ? 'text-[#34d399] font-semibold'
                            : r.rsi14 > 70
                              ? 'text-[#fb7185] font-semibold'
                              : 'text-slate-200'
                      }`}
                    >
                      {noBars || r.rsi14 === null ? 'NO_DATA' : r.rsi14.toFixed(1)}
                    </td>
                    <td className={`px-3 py-2 whitespace-nowrap ${stochTone}`}>
                      <div>{stochText}</div>
                      <div className="text-[10px] font-sans opacity-90">{stochLabel}</div>
                    </td>
                    <td
                      className={`px-3 py-2 text-right ${
                        r.rvol >= 1.2
                          ? 'text-[#38bdf8] font-semibold'
                          : 'text-slate-300'
                      }`}
                    >
                      {noBars ? '—' : `${r.rvol.toFixed(2)}x`}
                    </td>
                    <td
                      className={`px-3 py-2 text-right ${
                        noBars
                          ? 'text-slate-500'
                          : (r.estimatedRR ?? 0) >= 1.75
                            ? 'text-[#34d399] font-semibold'
                            : (r.estimatedRR ?? 0) >= 1.35
                              ? 'text-amber-300'
                              : 'text-slate-400'
                      }`}
                    >
                      {noBars || !r.estimatedRR ? '—' : `${r.estimatedRR.toFixed(2)}R`}
                    </td>
                    <td className="px-3 py-2 text-right text-slate-300">
                      {fmtTurnover(r.turnoverUsd)}
                    </td>
                    <td className="px-3 py-2 text-right text-slate-200">
                      {noBars ? '—' : `${(r.conviction * 100).toFixed(0)}%`}
                    </td>
                    <td
                      className={`px-3 py-2 font-sans font-semibold whitespace-nowrap ${
                        !hasQuote ? 'text-amber-400' : ratingColor(r.rating)
                      }`}
                    >
                      <div>{!hasQuote ? 'NO_FEED' : r.rating}</div>
                      {r.executable && (
                        <div className="text-[10px] font-mono text-[#34d399]">EXEC READY</div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
