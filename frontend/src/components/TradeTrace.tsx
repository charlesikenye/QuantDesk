import { useMemo, useState } from 'react';
import { Check, Copy } from 'lucide-react';
import type { DeskEvent } from '../types/desk.ts';

interface TradeTraceProps {
  events: DeskEvent[];
  fullView?: boolean;
}

const EVENT_COLORS: Record<string, string> = {
  CYCLE_START: 'text-[#38bdf8]',
  SIGNAL_FOUND: 'text-sky-300',
  DEBATE_RESULT: 'text-slate-200',
  ENTRY_EXECUTED: 'text-[#34d399]',
  EXIT_EXECUTED: 'text-[#34d399]',
  KERNEL_REJECTED: 'text-[#fb7185]',
  KILL_SWITCH_TRIGGERED: 'text-[#fb7185]',
  COVERAGE_PROBE: 'text-amber-300',
};

export function TradeTrace({ events, fullView = false }: TradeTraceProps) {
  const [filterType, setFilterType] = useState<string>('ALL');
  const [search, setSearch] = useState('');
  const [copied, setCopied] = useState(false);

  const eventTypes = useMemo(() => {
    const set = new Set<string>(['ALL']);
    for (const ev of events) set.add(ev.event_type);
    return Array.from(set);
  }, [events]);

  const filtered = useMemo(() => {
    return events.filter((ev) => {
      if (filterType !== 'ALL' && ev.event_type !== filterType) return false;
      if (!search.trim()) return true;
      const q = search.toLowerCase();
      return (
        ev.event_type.toLowerCase().includes(q) ||
        JSON.stringify(ev.payload).toLowerCase().includes(q)
      );
    });
  }, [events, filterType, search]);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(JSON.stringify(filtered, null, 2));
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Ignore clipboard failure in restricted context
    }
  };

  return (
    <section className="rounded-lg border border-[#334155] bg-[#0F1624] flex flex-col">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#334155] px-4 py-2.5">
        <div className="flex items-center gap-3">
          <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
            Trade Trace
          </h2>
          <span className="text-xs font-mono tabular-nums text-slate-400">
            {filtered.length} events
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {fullView && (
            <>
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter payload..."
                className="rounded border border-[#334155] bg-[#090D16] px-2.5 py-1 text-xs font-mono text-[#f1f5f9] focus:outline-none focus:border-[#38bdf8]"
              />
              <select
                aria-label="Filter event type"
                value={filterType}
                onChange={(e) => setFilterType(e.target.value)}
                className="rounded border border-[#334155] bg-[#090D16] px-2 py-1 text-xs font-mono text-[#f1f5f9] focus:outline-none focus:border-[#38bdf8]"
              >
                {eventTypes.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </>
          )}

          <button
            type="button"
            onClick={() => void handleCopy()}
            className="inline-flex items-center gap-1.5 rounded border border-[#334155] bg-[#090D16] px-2.5 py-1 text-xs text-slate-300 hover:text-[#f1f5f9] cursor-pointer"
          >
            {copied ? (
              <Check className="h-3.5 w-3.5 text-[#34d399]" />
            ) : (
              <Copy className="h-3.5 w-3.5" />
            )}
            {copied ? 'Copied' : 'Copy Log'}
          </button>
        </div>
      </div>

      <div
        className={`overflow-y-auto divide-y divide-[#334155]/50 font-mono text-xs tabular-nums ${
          fullView ? 'max-h-[68vh]' : 'max-h-[210px]'
        }`}
      >
        {filtered.length === 0 ? (
          <div className="px-4 py-8 text-center text-slate-400">
            No trace events match current filters.
          </div>
        ) : (
          filtered.map((ev) => (
            <div
              key={ev.id}
              className="grid grid-cols-1 md:grid-cols-[150px_190px_1fr] gap-2 px-4 py-2 hover:bg-[#090D16]/60 items-start"
            >
              <span className="text-slate-400">
                {new Date(ev.timestamp_utc).toLocaleTimeString()}
              </span>
              <span
                className={`font-semibold ${
                  EVENT_COLORS[ev.event_type] ?? 'text-slate-200'
                }`}
              >
                {ev.event_type}
              </span>
              <span className="text-slate-300 break-all">
                {JSON.stringify(ev.payload)}
              </span>
            </div>
          ))
        )}
      </div>
    </section>
  );
}
