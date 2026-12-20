import { useMemo, useState } from 'react';
import type {
  AgentId,
  AgentInfo,
  AgentNodeState,
  HuntingTarget,
  HuntLead,
  HuntStatus,
  MarketVenueId,
  VenueAgentActivity,
} from '../types/desk.ts';

interface AgentCanvasProps {
  agents: AgentInfo[];
  cycleCount: number;
  venueActivity?: VenueAgentActivity[];
  activeSymbol?: string;
  activeTarget?: HuntingTarget | null;
  currentDeskIndex?: number;
  huntStatus?: HuntStatus;
  huntLeads?: HuntLead[];
  vetoReason?: string | null;
  autoFollow?: boolean;
  onToggleAutoFollow?: () => void;
  onSelectVenue?: (venue: MarketVenueId, symbol: string) => void;
  expanded?: boolean;
}

const DESK_INDEX_BY_ID: Record<AgentId, number> = {
  scout: 0,
  crawler: 1,
  social_ai: 2,
  newsbot: 3,
  chartbot: 4,
  skeptic: 5,
  risk_pm: 6,
  coordinator: 7,
};

const STATE_STYLES: Record<
  AgentNodeState,
  { stroke: string; text: string; screen: string; label: string }
> = {
  idle: {
    stroke: '#334155',
    text: 'text-slate-400',
    screen: '#1e293b',
    label: 'WATCHING',
  },
  thinking: {
    stroke: '#3b82f6',
    text: 'text-blue-400',
    screen: '#1d4ed8',
    label: 'SCANNING',
  },
  arguing: {
    stroke: '#f59e0b',
    text: 'text-amber-300',
    screen: '#b45309',
    label: 'HOLD / FLAG',
  },
  verdict: {
    stroke: '#34d399',
    text: 'text-[#34d399]',
    screen: '#059669',
    label: 'STAMPED',
  },
  vetoed: {
    stroke: '#fb7185',
    text: 'text-[#fb7185]',
    screen: '#be123c',
    label: 'SHREDDED',
  },
};

const AGENT_ACCENTS: Record<AgentId, string> = {
  scout: '#38bdf8',
  crawler: '#a78bfa',
  social_ai: '#f472b6',
  newsbot: '#fbbf24',
  chartbot: '#34d399',
  skeptic: '#fb7185',
  risk_pm: '#60a5fa',
  coordinator: '#2dd4bf',
};

const ROLE_SHORT: Record<AgentId, string> = {
  scout: 'TIER 1 · WIDE SCAN INTAKE',
  crawler: 'TIER 2 · NEWS COLLECTOR',
  social_ai: 'TIER 2 · SENTIMENT SCORER',
  newsbot: 'TIER 2 · FLOW & SPREAD',
  chartbot: 'TIER 2 · BOSWAVES + STOCH',
  skeptic: 'TIER 3 · GATEKEEPER / VETO',
  risk_pm: 'TIER 4 · SIZEMATH KERNEL',
  coordinator: 'TIER 4 · POWER POSITION',
};

const HUNT_STATUS_META: Record<
  HuntStatus,
  { label: string; color: string; bg: string }
> = {
  IDLE: { label: 'IDLE', color: 'text-slate-400', bg: 'border-[#334155] bg-[#090D16]' },
  SCANNING: {
    label: 'TIER 1 · SCANNING',
    color: 'text-[#38bdf8]',
    bg: 'border-[#38bdf8]/50 bg-[#38bdf8]/10',
  },
  DEEP_DIVE: {
    label: 'TIER 2 · DEEP DIVE',
    color: 'text-amber-300',
    bg: 'border-amber-400/50 bg-amber-400/10',
  },
  VETOED: {
    label: 'TIER 3 · FILE SHREDDED',
    color: 'text-[#fb7185]',
    bg: 'border-[#fb7185]/60 bg-[#fb7185]/12',
  },
  CLEARED: {
    label: 'TIER 4 · CLEARED',
    color: 'text-[#34d399]',
    bg: 'border-[#34d399]/50 bg-[#34d399]/10',
  },
  EXECUTING: {
    label: 'TIER 4 · EXECUTING',
    color: 'text-[#34d399]',
    bg: 'border-[#34d399]/70 bg-[#34d399]/15',
  },
  CRITICAL_FAILURE: {
    label: 'CRITICAL_FAILURE · HALTED',
    color: 'text-[#fb7185]',
    bg: 'border-[#fb7185] bg-[#fb7185]/20',
  },
};

function PixelDeskAvatar({
  id,
  state,
  compact = false,
}: {
  id: AgentId;
  state: AgentNodeState;
  compact?: boolean;
}) {
  const accent = AGENT_ACCENTS[id];
  const st = STATE_STYLES[state];
  return (
    <svg
      viewBox="0 0 48 40"
      className={compact ? 'w-10 h-8 shrink-0' : 'w-12 h-10 shrink-0'}
      style={{ imageRendering: 'pixelated' }}
      aria-hidden="true"
    >
      <rect x="6" y="4" width="24" height="16" fill="#0f172a" stroke={st.stroke} strokeWidth="2" />
      <rect x="8" y="6" width="20" height="12" fill={st.screen} fillOpacity={state === 'idle' ? '0.2' : '0.5'} />
      <rect x="10" y="9" width="6" height="2" fill={accent} fillOpacity={state === 'idle' ? '0.45' : '1'} />
      <rect x="18" y="9" width="8" height="2" fill="#f1f5f9" fillOpacity={state === 'idle' ? '0.25' : '0.7'} />
      <rect x="10" y="13" width="10" height="2" fill={st.stroke} />
      <rect x="22" y="13" width="4" height="2" fill={accent} fillOpacity={state === 'idle' ? '0.4' : '1'} />
      <rect x="16" y="20" width="4" height="4" fill="#334155" />
      <rect x="2" y="24" width="44" height="6" fill="#1e293b" stroke="#334155" strokeWidth="1" />
      <rect x="4" y="30" width="4" height="8" fill="#0f172a" />
      <rect x="40" y="30" width="4" height="8" fill="#0f172a" />
      <rect x="33" y="10" width="8" height="8" fill="#e2e8f0" fillOpacity={state === 'idle' ? '0.55' : '1'} />
      <rect x="33" y="8" width="8" height="3" fill={accent} fillOpacity={state === 'idle' ? '0.5' : '1'} />
      <rect x="34" y="13" width="2" height="2" fill="#090d16" />
      <rect x="38" y="13" width="2" height="2" fill="#090d16" />
      <rect x="32" y="18" width="10" height="6" fill={accent} fillOpacity={state === 'idle' ? '0.35' : '0.85'} />
      <rect x="12" y="25" width="14" height="3" fill="#475569" />
    </svg>
  );
}

function verdictTone(verdict: string): string {
  if (verdict === 'LONG' || verdict === 'PASS' || verdict === 'CLEARED' || verdict === 'EXECUTE') {
    return 'text-[#34d399]';
  }
  if (verdict === 'VETO' || verdict === 'VETOED' || verdict === 'SHREDDED' || verdict === 'BLOCKED') {
    return 'text-[#fb7185]';
  }
  if (verdict === 'SHORT') {
    return 'text-[#38bdf8]';
  }
  if (verdict === 'NO_DATA' || verdict === 'HOLD_ZONE') {
    return 'text-amber-300';
  }
  return 'text-slate-400';
}

function fmtTurnover(v?: number): string {
  if (!v || v <= 0) return '—';
  if (v >= 1_000_000) return `$${(v / 1_000_000).toFixed(1)}M`;
  if (v >= 1_000) return `$${(v / 1_000).toFixed(0)}K`;
  return `$${v.toFixed(0)}`;
}

export function AgentCanvas({
  agents,
  cycleCount,
  venueActivity = [],
  activeSymbol,
  activeTarget = null,
  currentDeskIndex = -1,
  huntStatus = 'IDLE',
  huntLeads = [],
  vetoReason = null,
  autoFollow = true,
  onToggleAutoFollow,
  onSelectVenue,
  expanded = false,
}: AgentCanvasProps) {
  const [selectedId, setSelectedId] = useState<AgentId>('coordinator');
  const [activityFilter, setActivityFilter] = useState<'all' | 'nse' | 'global' | 'leads'>('all');
  const agentMap = new Map(agents.map((a) => [a.id, a]));
  const selectedAgent = agentMap.get(selectedId) ?? agents[0];

  const chief = agentMap.get('coordinator');
  const skeptic = agentMap.get('skeptic');
  const riskPm = agentMap.get('risk_pm');
  const analystPod = (['crawler', 'social_ai', 'newsbot', 'chartbot'] as AgentId[])
    .map((id) => agentMap.get(id))
    .filter((a): a is AgentInfo => Boolean(a));
  const scout = agentMap.get('scout');

  const leadSymbols = useMemo(
    () => new Set(huntLeads.map((l) => `${l.venue}::${l.symbol}`)),
    [huntLeads],
  );

  const visibleActivity = useMemo(() => {
    const base = [...venueActivity].sort(
      (a, b) => (b.globalScore ?? 0) - (a.globalScore ?? 0),
    );
    if (activityFilter === 'nse') return base.filter((x) => x.venue === 'nse_kenya');
    if (activityFilter === 'global') return base.filter((x) => x.venue !== 'nse_kenya');
    if (activityFilter === 'leads') {
      return base.filter((x) => leadSymbols.has(`${x.venue}::${x.symbol}`));
    }
    return base;
  }, [venueActivity, activityFilter, leadSymbols]);

  const nseCount = venueActivity.filter((v) => v.venue === 'nse_kenya').length;
  const statusMeta = HUNT_STATUS_META[huntStatus] ?? HUNT_STATUS_META.IDLE;
  const isVetoed = huntStatus === 'VETOED';

  const renderDeskNode = (
    agent: AgentInfo | undefined,
    opts?: { elevated?: boolean; wide?: boolean; dimWhenIdle?: boolean },
  ) => {
    if (!agent) return null;
    const deskIdx = DESK_INDEX_BY_ID[agent.id];
    const hasFile = Boolean(activeTarget && currentDeskIndex === deskIdx);
    const st = STATE_STYLES[agent.state];
    const isSelected = selectedId === agent.id;
    const isDimmed =
      Boolean(opts?.dimWhenIdle) && agent.state === 'idle' && !hasFile;

    return (
      <button
        key={agent.id}
        type="button"
        onClick={() => setSelectedId(agent.id)}
        className={`w-full text-left rounded-md bg-[#090D16] transition-all cursor-pointer flex flex-col gap-1.5 relative ${
          opts?.elevated ? 'p-3 shadow-[0_0_24px_rgba(45,212,191,0.08)]' : 'p-2.5'
        } ${isDimmed ? 'opacity-55 hover:opacity-85' : 'opacity-100'}`}
        style={{
          border: `${isSelected || hasFile ? 2 : 1}px solid ${
            hasFile
              ? isVetoed && agent.id === 'skeptic'
                ? '#fb7185'
                : '#38bdf8'
              : isSelected
                ? '#f1f5f9'
                : st.stroke
          }`,
        }}
      >
        {/* Active File badge pinned onto the desk currently holding the file */}
        {hasFile && activeTarget && (
          <span
            className={`absolute -top-2.5 right-2 px-1.5 py-0.5 rounded font-mono text-[9px] font-bold tracking-wide border ${
              isVetoed
                ? 'bg-[#450a0a] border-[#fb7185] text-[#fb7185]'
                : 'bg-[#082f49] border-[#38bdf8] text-[#38bdf8]'
            }`}
          >
            FILE: {activeTarget.symbol} · {Math.round(activeTarget.score)}%
          </span>
        )}

        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="font-mono text-[10px] text-slate-400 leading-none mb-1">
              {ROLE_SHORT[agent.id]}
            </div>
            <div className="font-display text-xs font-semibold text-[#f1f5f9] truncate">
              {agent.name}
            </div>
            {opts?.elevated && (
              <div className="text-[10px] text-slate-400 mt-0.5 line-clamp-1">
                {agent.summary}
              </div>
            )}
          </div>
          <PixelDeskAvatar
            id={agent.id}
            state={agent.state}
            compact={!opts?.elevated}
          />
        </div>

        <div className="flex items-center justify-between gap-2 border-t border-[#334155]/60 pt-1.5 font-mono text-[10px] tabular-nums">
          <span className={`font-semibold truncate ${verdictTone(agent.verdict)}`}>
            {agent.verdict.slice(0, 14)}
          </span>
          <span className="text-slate-400 shrink-0">
            {agent.state === 'idle' ? 'WATCHING / IDLE' : `${st.label} · ${agent.confidence}%`}
          </span>
        </div>
      </button>
    );
  };

  return (
    <section className="rounded-lg border border-[#334155] bg-[#0F1624] flex flex-col overflow-hidden">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2.5 border-b border-[#334155] px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2.5 min-w-0">
          <h2 className="font-display text-sm font-semibold text-[#f1f5f9] whitespace-nowrap">
            Hunting Funnel Floor
          </h2>
          <span
            className={`px-2 py-0.5 rounded border text-[10px] font-mono font-semibold ${statusMeta.bg} ${statusMeta.color}`}
          >
            {statusMeta.label}
          </span>
          {activeTarget && (
            <span className="text-[11px] font-mono text-slate-300 truncate">
              Target: <strong className="text-[#f1f5f9]">{activeTarget.symbol}</strong>{' '}
              ({activeTarget.venueLabel} · {Math.round(activeTarget.score)}%)
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {onToggleAutoFollow && (
            <button
              type="button"
              onClick={onToggleAutoFollow}
              className={`px-2.5 py-1 rounded border text-[10px] font-mono font-semibold cursor-pointer transition-colors ${
                autoFollow
                  ? 'border-[#38bdf8] bg-[#38bdf8]/15 text-[#38bdf8]'
                  : 'border-[#334155] bg-[#090D16] text-slate-400 hover:text-[#f1f5f9]'
              }`}
            >
              {autoFollow ? 'Auto-Follow: ON' : 'Follow Hunt'}
            </button>
          )}
        </div>
      </div>

      {/* Physical Office Hierarchy Grid */}
      <div
        className={`p-3.5 flex flex-col gap-3 ${expanded ? 'min-h-[360px]' : ''}`}
        style={{
          backgroundImage:
            'linear-gradient(to right, rgba(51,65,85,0.2) 1px, transparent 1px), linear-gradient(to bottom, rgba(51,65,85,0.2) 1px, transparent 1px)',
          backgroundSize: '28px 28px',
        }}
      >
        {/* TOP / BACK CENTER: CHIEFLEAD (Power Position — Tier 4 Final Authority) */}
        <div className="flex flex-col items-center">
          <div className="w-full max-w-md">
            {renderDeskNode(chief, { elevated: true, dimWhenIdle: true })}
          </div>
          <div
            className={`text-[10px] font-mono py-1 flex items-center gap-2 ${
              isVetoed ? 'text-[#fb7185]' : 'text-slate-500'
            }`}
            aria-hidden="true"
          >
            <span>▲</span>
            <span>
              {isVetoed
                ? 'ACCESS BLOCKED — SHREDDED AT TIER 3 GATEKEEPER'
                : 'CLEARED FILES ONLY → CHIEF FINAL AUTHORITY'}
            </span>
            <span>▲</span>
          </div>
        </div>

        {/* UPPER-MID: TIER 3 GATEKEEPER (VETASKS) & TIER 4 RISK (SIZEMATH) */}
        <div className="space-y-2">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 max-w-3xl mx-auto w-full">
            {renderDeskNode(skeptic, { dimWhenIdle: true })}
            {renderDeskNode(riskPm, { dimWhenIdle: true })}
          </div>

          {isVetoed && (
            <div className="max-w-3xl mx-auto w-full rounded border border-[#fb7185]/70 bg-[#450a0a]/60 px-3 py-1.5 flex items-center justify-between gap-2 text-[11px] font-mono">
              <span className="font-bold text-[#fb7185] shrink-0">
                FILE SHREDDED — BLOCKED FROM CHIEF
              </span>
              <span className="text-rose-200/90 truncate">
                {vetoReason ?? 'Skeptic vetoed the Active File at Tier 3.'}
              </span>
            </div>
          )}
        </div>

        <div className="flex items-center justify-center text-[10px] font-mono text-slate-500 -my-1" aria-hidden="true">
          ▲ TIER 2 DEEP DIVE (ACTIVE FILE ONLY) → TIER 3 SKEPTIC AUDIT ▲
        </div>

        {/* MID: TIER 2 ANALYST POD (stay dimmed as WATCHING / IDLE until file arrives) */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
          {analystPod.map((agent) => renderDeskNode(agent, { dimWhenIdle: true }))}
        </div>

        <div className="flex items-center justify-center text-[10px] font-mono text-[#38bdf8]/80 -my-1" aria-hidden="true">
          ▲ TOP 1–3 LEADS ESCALATED AS ACTIVE FILE ▲
        </div>

        {/* FRONT / BOTTOM: TIER 1 WIDE INTAKE BAR (SCANCHARTS / Scout) */}
        <div className="rounded-md border border-[#38bdf8]/40 bg-[#090D16]/90 p-2.5 space-y-2">
          {scout && (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <button
                type="button"
                onClick={() => setSelectedId('scout')}
                className="flex items-center gap-3 text-left min-w-0 cursor-pointer flex-1"
              >
                <PixelDeskAvatar id="scout" state={scout.state} compact />
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[10px] text-[#38bdf8]">
                      {ROLE_SHORT.scout}
                    </span>
                    <span className="font-display text-xs font-semibold text-[#f1f5f9]">
                      {scout.name}
                    </span>
                    <span className="text-[10px] font-mono text-slate-400">
                      · {venueActivity.length} scanned
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-300 truncate">
                    {scout.summary}
                  </div>
                </div>
              </button>

              <div className="flex items-center gap-2 font-mono text-[10px] shrink-0">
                <span className={`font-semibold ${verdictTone(scout.verdict)}`}>
                  {scout.verdict}
                </span>
                <span className="text-slate-400">
                  Cycle #{cycleCount}
                </span>
              </div>
            </div>
          )}

          {/* Top 1–3 Lead Opportunities */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 border-t border-[#334155]/60 pt-2">
            {huntLeads.length > 0 ? (
              huntLeads.map((lead, idx) => {
                const isPrimary = idx === 0;
                const isFocused = activeSymbol === lead.symbol;
                return (
                  <button
                    key={`${lead.venue}-${lead.symbol}`}
                    type="button"
                    onClick={() => onSelectVenue?.(lead.venue, lead.symbol)}
                    className={`rounded border px-2.5 py-1.5 text-left transition-colors cursor-pointer ${
                      isPrimary
                        ? 'border-[#38bdf8]/70 bg-[#38bdf8]/10 hover:bg-[#38bdf8]/15'
                        : isFocused
                          ? 'border-slate-400 bg-slate-800/60'
                          : 'border-[#334155] bg-[#0F1624] hover:border-slate-500'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 font-mono text-[10px]">
                      <span className="font-semibold text-[#f1f5f9] truncate">
                        #{idx + 1} {lead.symbol}
                      </span>
                      <span
                        className={
                          lead.sessionBadge === 'LIVE'
                            ? 'text-[#34d399]'
                            : 'text-amber-300'
                        }
                      >
                        {Math.round(lead.score)}% · {lead.sessionBadge}
                      </span>
                    </div>
                    <div className="text-[10px] font-mono text-slate-400 truncate mt-0.5">
                      {lead.venueLabel} · RVOL {lead.rvol.toFixed(1)}x · RSI {lead.rsi14 ?? '—'}
                    </div>
                  </button>
                );
              })
            ) : (
              <div className="col-span-3 text-[11px] font-mono text-slate-400 text-center py-1">
                Awaiting Tier 1 Scout to rank Top 1–3 Lead Opportunities...
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Selected Agent Inspector Strip */}
      {selectedAgent && (
        <div className="border-t border-[#334155] bg-[#090D16]/70 px-4 py-2 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2 min-w-0">
            <span className="font-display font-semibold text-[#f1f5f9] whitespace-nowrap">
              {selectedAgent.name}
            </span>
            <span className="text-slate-500" aria-hidden="true">·</span>
            <span className="text-slate-400 whitespace-nowrap">{selectedAgent.role}</span>
            <span className="text-slate-500 hidden sm:inline" aria-hidden="true">·</span>
            <span className="text-slate-200 truncate">{selectedAgent.summary}</span>
          </div>
          <div className="flex items-center gap-3 font-mono tabular-nums shrink-0">
            <span className={`font-semibold ${verdictTone(selectedAgent.verdict)}`}>
              {selectedAgent.verdict}
            </span>
            <span className="text-slate-400">
              Conf {selectedAgent.confidence}% · Desk {DESK_INDEX_BY_ID[selectedAgent.id]}
            </span>
          </div>
        </div>
      )}

      {/* Compact Tier 1 Wide Scan Activity Table */}
      {venueActivity.length > 0 && (
        <div className="border-t border-[#334155]">
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2 bg-[#090D16]/60 border-b border-[#334155]">
            <div className="flex items-center gap-3">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-300">
                Tier 1 Wide Scan Board
              </span>
              <span className="text-[11px] font-mono tabular-nums text-slate-400">
                {venueActivity.length} scanned ({nseCount} NSE · {huntLeads.length} leads)
              </span>
            </div>

            <div className="flex items-center gap-1.5 text-[11px]">
              {(
                [
                  { id: 'all', label: 'All' },
                  { id: 'leads', label: `Leads (${huntLeads.length})` },
                  { id: 'nse', label: `NSE (${nseCount})` },
                  { id: 'global', label: 'Global' },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActivityFilter(tab.id)}
                  className={`px-2 py-0.5 rounded border cursor-pointer transition-colors ${
                    activityFilter === tab.id
                      ? 'border-[#38bdf8] bg-[#38bdf8]/15 text-[#38bdf8]'
                      : 'border-[#334155] text-slate-400 hover:text-[#f1f5f9]'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>

          <div
            className={`overflow-x-auto overflow-y-auto ${
              expanded ? 'max-h-[300px]' : 'max-h-[180px]'
            }`}
          >
            <table className="w-full text-left text-[11px] border-collapse">
              <thead className="sticky top-0 bg-[#090D16] text-slate-400 border-b border-[#334155]">
                <tr>
                  <th className="px-3 py-1.5 font-medium text-right">Score</th>
                  <th className="px-3 py-1.5 font-medium">Symbol</th>
                  <th className="px-3 py-1.5 font-medium">Venue</th>
                  <th className="px-3 py-1.5 font-medium text-right">Turnover</th>
                  <th className="px-3 py-1.5 font-medium">Scan</th>
                  <th className="px-3 py-1.5 font-medium">Gatekeeper</th>
                  <th className="px-3 py-1.5 font-medium">Chief</th>
                  <th className="px-3 py-1.5 font-medium">Metrics</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#334155]/50 font-mono tabular-nums">
                {visibleActivity.map((item) => {
                  const isActive = activeSymbol === item.symbol;
                  const isLead = leadSymbols.has(`${item.venue}::${item.symbol}`);
                  const score = item.globalScore ?? 0;
                  return (
                    <tr
                      key={`${item.venue}-${item.symbol}`}
                      onClick={() => onSelectVenue?.(item.venue, item.symbol)}
                      className={`cursor-pointer transition-colors ${
                        isActive
                          ? 'bg-[#38bdf8]/12'
                          : isLead
                            ? 'bg-emerald-950/25 hover:bg-[#090D16]/60'
                            : 'hover:bg-[#090D16]/60'
                      }`}
                    >
                      <td
                        className={`px-3 py-1.5 text-right font-semibold ${
                          score >= 65
                            ? 'text-[#34d399]'
                            : score >= 45
                              ? 'text-[#38bdf8]'
                              : 'text-slate-400'
                        }`}
                      >
                        {score > 0 ? `${score.toFixed(1)}%` : '—'}
                      </td>
                      <td className="px-3 py-1.5 font-semibold text-[#f1f5f9] whitespace-nowrap">
                        {item.symbol}
                      </td>
                      <td className="px-3 py-1.5 font-sans text-slate-400 whitespace-nowrap">
                        {item.venueLabel}
                      </td>
                      <td className="px-3 py-1.5 text-right text-slate-300">
                        {fmtTurnover(item.turnoverUsd)}
                      </td>
                      <td className={`px-3 py-1.5 font-semibold ${verdictTone(item.scoutVerdict)}`}>
                        {item.scoutVerdict}
                      </td>
                      <td className={`px-3 py-1.5 font-semibold ${verdictTone(item.skepticVerdict)}`}>
                        {item.skepticVerdict}
                      </td>
                      <td className={`px-3 py-1.5 font-semibold ${verdictTone(item.coordinatorVerdict)}`}>
                        {item.coordinatorVerdict}
                      </td>
                      <td className="px-3 py-1.5 font-sans text-slate-300 truncate max-w-[220px]">
                        {item.summary}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}
