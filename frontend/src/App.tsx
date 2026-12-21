import { useState } from 'react';
import { AgentCanvas } from './components/AgentCanvas.tsx';
import { AIAnalyst } from './components/AIAnalyst.tsx';
import { ConfluenceGauge } from './components/ConfluenceGauge.tsx';
import { DarwinPanel } from './components/DarwinPanel.tsx';
import { DashboardShell, type DeskTab } from './components/DashboardShell.tsx';
import { MarketTape } from './components/MarketTape.tsx';
import { OrderBook } from './components/OrderBook.tsx';
import { PriceChart } from './components/PriceChart.tsx';
import { RiskPanel } from './components/RiskPanel.tsx';
import { TacticalHuntPanel } from './components/TacticalHuntPanel.tsx';
import { TechnicalScreener } from './components/TechnicalScreener.tsx';
import { TradeTrace } from './components/TradeTrace.tsx';
import { useDeskWebSocket } from './hooks/useDeskWebSocket.ts';
import { apiFetch } from './lib/api.ts';
import type { DeskState, ExecutionMode, MarketVenueId } from './types/desk.ts';

export default function App() {
  const { state, setState, connected, l2Book, l2Connected, error, refreshState } =
    useDeskWebSocket();
  const [activeTab, setActiveTab] = useState<DeskTab>('dashboard');
  const [probing, setProbing] = useState(false);
  const [cycling, setCycling] = useState(false);
  const [autoFollow, setAutoFollow] = useState(true);
  const [manualPin, setManualPin] = useState<{
    venue: MarketVenueId;
    symbol: string;
  } | null>(null);

  const handleRunProbe = async () => {
    setProbing(true);
    try {
      const res = await apiFetch('/api/probe', { method: 'POST' });
      if (res.ok) {
        const json = (await res.json()) as { state?: DeskState };
        if (json.state) setState(json.state);
      }
    } finally {
      setProbing(false);
    }
  };

  const handleRunCycle = async () => {
    setCycling(true);
    try {
      const res = await apiFetch('/api/cycle', { method: 'POST' });
      if (res.ok) {
        const json = (await res.json()) as { state?: DeskState };
        if (json.state) setState(json.state);
      }
    } finally {
      setCycling(false);
    }
  };

  const handleSelectInstrument = async (
    venue: MarketVenueId,
    symbol: string,
    interval = state?.activeInterval ?? '15m',
    pinManually = true,
  ) => {
    if (pinManually) {
      setAutoFollow(false);
      setManualPin({ venue, symbol });
    }
    const res = await apiFetch('/api/active-instrument', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ venue, symbol, interval }),
    });
    if (res.ok) {
      const json = (await res.json()) as { state?: DeskState };
      if (json.state) setState(json.state);
    }
  };

  const handleRunTimeMachine = async (
    venue: MarketVenueId,
    symbol: string,
    side: 'LONG' | 'SHORT',
  ) => {
    const res = await apiFetch('/api/timemachine/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ venue, symbol, side }),
    });
    if (res.ok) {
      const json = (await res.json()) as { result?: DeskState['timeMachine'] };
      if (json.result) {
        setState((prev) => (prev ? { ...prev, timeMachine: json.result } : prev));
      }
    }
  };

  const handleRefreshPelosi = async (venue: MarketVenueId, symbol: string) => {
    const res = await apiFetch(
      `/api/pelosi?venue=${encodeURIComponent(venue)}&symbol=${encodeURIComponent(symbol)}`,
    );
    if (res.ok) {
      const json = (await res.json()) as { context?: DeskState['pelosiContext'] };
      if (json.context) {
        setState((prev) => (prev ? { ...prev, pelosiContext: json.context } : prev));
      }
    }
  };

  const handleToggleAutoFollow = () => {
    setAutoFollow((prev) => {
      const next = !prev;
      if (next) {
        setManualPin(null);
        const target = state?.activeTarget ?? state?.active_target;
        if (target) {
          void handleSelectInstrument(
            target.venue,
            target.symbol,
            state?.activeInterval ?? '15m',
            false,
          );
        }
      }
      return next;
    });
  };

  const handleToggleExecutionMode = async (mode: ExecutionMode) => {
    const res = await apiFetch('/api/execution-mode', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode }),
    });
    if (res.ok) {
      const json = (await res.json()) as { state?: DeskState };
      if (json.state) setState(json.state);
    }
  };

  const handleFlattenAll = async () => {
    const res = await apiFetch('/api/flatten', { method: 'POST' });
    if (res.ok) {
      const json = (await res.json()) as { state?: DeskState };
      if (json.state) setState(json.state);
    }
  };

  const handleTriggerKillSwitch = async () => {
    const res = await apiFetch('/api/kill-switch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reason: 'OPERATOR_MANUAL_HALT' }),
    });
    if (res.ok) {
      const json = (await res.json()) as { state?: DeskState };
      if (json.state) setState(json.state);
    }
  };

  const handleResetKillSwitch = async (code: string) => {
    const res = await apiFetch('/api/reset-kill-switch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code }),
    });
    const json = (await res.json()) as {
      ok: boolean;
      reason: string;
      state?: DeskState;
    };
    if (json.state) setState(json.state);
    return { ok: json.ok, reason: json.reason };
  };

  const handleExecuteConfluence = async () => {
    const res = await apiFetch('/api/execute-confluence', { method: 'POST' });
    const json = (await res.json()) as {
      executed: boolean;
      reason: string;
      state?: DeskState;
    };
    if (json.state) setState(json.state);
    return { executed: json.executed, reason: json.reason };
  };

  if (!state) {
    return (
      <div className="min-h-screen bg-[#090D16] text-[#f1f5f9] flex items-center justify-center p-6">
        <div className="rounded-lg border border-[#334155] bg-[#0F1624] p-6 max-w-md w-full space-y-3 text-center">
          <div className="font-display text-base font-semibold">
            {error ? 'Unable to reach QuantDesk Engine' : 'Initializing QuantDesk...'}
          </div>
          <p className="text-xs text-slate-400">
            {error ?? 'Connecting to SQLite bar archive and live market adapters.'}
          </p>
          {error && (
            <button
              type="button"
              onClick={() => void refreshState()}
              className="rounded bg-[#38bdf8] px-4 py-1.5 text-xs font-semibold text-[#090D16] cursor-pointer"
            >
              Retry Connection
            </button>
          )}
        </div>
      </div>
    );
  }

  return (
    <DashboardShell
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      connected={connected}
      probing={probing}
      cycling={cycling}
      executionMode={state.executionMode ?? 'PAPER'}
      liveBrokerConfigured={Boolean(state.liveBrokerConfigured)}
      brokerProvider={state.brokerProvider ?? 'PaperBroker'}
      criticalFailure={Boolean(state.criticalFailure)}
      criticalFailureReasons={state.criticalFailureReasons ?? []}
      onToggleExecutionMode={(mode) => void handleToggleExecutionMode(mode)}
      onRunProbe={() => void handleRunProbe()}
      onRunCycle={() => void handleRunCycle()}
      cycleCount={state.cycleCount}
      lastCycleUtc={state.lastCycleUtc}
    >
      {activeTab === 'dashboard' && (() => {
        const activeTarget = state.activeTarget ?? state.active_target ?? null;
        const currentDeskIdx = state.currentDeskIndex ?? state.current_desk_index ?? -1;
        const viewVenue =
          autoFollow && activeTarget
            ? activeTarget.venue
            : (manualPin?.venue ?? state.activeVenue);
        const viewSymbol =
          autoFollow && activeTarget
            ? activeTarget.symbol
            : (manualPin?.symbol ?? state.activeSymbol);

        return (
          <div className="space-y-4">
            {/* Top Row: Hunting Funnel Office Hierarchy (wide) + Order Book */}
            <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-stretch">
              <div className="xl:col-span-8">
                <AgentCanvas
                  agents={state.agents}
                  cycleCount={state.cycleCount}
                  venueActivity={state.venueActivity ?? []}
                  activeSymbol={viewSymbol}
                  activeTarget={activeTarget}
                  currentDeskIndex={currentDeskIdx}
                  huntStatus={state.huntStatus ?? 'IDLE'}
                  huntLeads={state.huntLeads ?? []}
                  vetoReason={state.vetoReason ?? null}
                  autoFollow={autoFollow}
                  onToggleAutoFollow={handleToggleAutoFollow}
                  onSelectVenue={(v, s) => void handleSelectInstrument(v, s)}
                />
              </div>
              <div className="xl:col-span-4">
                <OrderBook
                  book={l2Book}
                  l2Connected={l2Connected}
                  activeSymbol={viewSymbol}
                />
              </div>
            </div>

            {/* Tactical Hunt Agents Live Row */}
            <TacticalHuntPanel
              activeVenue={viewVenue}
              activeSymbol={viewSymbol}
              pelosiContext={state.pelosiContext}
              timeMachine={state.timeMachine}
              entryMonitor={state.entryMonitor}
              bracketState={state.bracketState}
              onRunTimeMachine={(side) =>
                handleRunTimeMachine(viewVenue, viewSymbol, side)
              }
              onRefreshPelosi={() => handleRefreshPelosi(viewVenue, viewSymbol)}
            />

            {/* Middle Row: Price Chart + Risk Panel */}
            <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-stretch">
              <div className="xl:col-span-8">
                <PriceChart
                  activeVenue={viewVenue}
                  activeSymbol={viewSymbol}
                  activeInterval={state.activeInterval}
                  tape={state.tape}
                  onSelectInstrument={(v, s, iv) =>
                    void handleSelectInstrument(v, s, iv)
                  }
                />
              </div>
            <div className="xl:col-span-4">
              <RiskPanel
                risk={state.risk}
                positions={state.positions}
                trades={state.trades}
                onFlattenAll={handleFlattenAll}
                onTriggerKillSwitch={handleTriggerKillSwitch}
                onResetKillSwitch={handleResetKillSwitch}
              />
            </div>
          </div>

          {/* Bottom Row: Trade Trace + Confluence Gauge */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-stretch">
            <div className="xl:col-span-9">
              <TradeTrace events={state.events} />
            </div>
            <div className="xl:col-span-3">
              <ConfluenceGauge
                confluencePct={state.confluencePct ?? 0}
                proposal={state.pendingProposal ?? null}
                killSwitchHalted={state.risk?.killSwitchHalted ?? Boolean(state.criticalFailure)}
                onExecuteConfluence={handleExecuteConfluence}
              />
            </div>
          </div>
          </div>
        );
      })()}

      {activeTab === 'agents' && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-stretch">
            <div className="xl:col-span-9">
              <AgentCanvas
                agents={state.agents}
                cycleCount={state.cycleCount}
                venueActivity={state.venueActivity ?? []}
                activeSymbol={
                  autoFollow && (state.activeTarget ?? state.active_target)
                    ? (state.activeTarget ?? state.active_target)!.symbol
                    : (manualPin?.symbol ?? state.activeSymbol)
                }
                activeTarget={state.activeTarget ?? state.active_target ?? null}
                currentDeskIndex={state.currentDeskIndex ?? state.current_desk_index ?? -1}
                huntStatus={state.huntStatus ?? 'IDLE'}
                huntLeads={state.huntLeads ?? []}
                vetoReason={state.vetoReason ?? null}
                autoFollow={autoFollow}
                onToggleAutoFollow={handleToggleAutoFollow}
                onSelectVenue={(v, s) => void handleSelectInstrument(v, s)}
                expanded
              />
            </div>
            <div className="xl:col-span-3">
              <ConfluenceGauge
                confluencePct={state.confluencePct ?? 0}
                proposal={state.pendingProposal ?? null}
                killSwitchHalted={state.risk?.killSwitchHalted ?? Boolean(state.criticalFailure)}
                onExecuteConfluence={handleExecuteConfluence}
              />
            </div>
          </div>

          <TacticalHuntPanel
            activeVenue={
              autoFollow && (state.activeTarget ?? state.active_target)
                ? (state.activeTarget ?? state.active_target)!.venue
                : (manualPin?.venue ?? state.activeVenue)
            }
            activeSymbol={
              autoFollow && (state.activeTarget ?? state.active_target)
                ? (state.activeTarget ?? state.active_target)!.symbol
                : (manualPin?.symbol ?? state.activeSymbol)
            }
            pelosiContext={state.pelosiContext}
            timeMachine={state.timeMachine}
            entryMonitor={state.entryMonitor}
            bracketState={state.bracketState}
            onRunTimeMachine={(side) => {
              const t = autoFollow ? (state.activeTarget ?? state.active_target) : null;
              const v = t ? t.venue : (manualPin?.venue ?? state.activeVenue);
              const s = t ? t.symbol : (manualPin?.symbol ?? state.activeSymbol);
              return handleRunTimeMachine(v, s, side);
            }}
            onRefreshPelosi={() => {
              const t = autoFollow ? (state.activeTarget ?? state.active_target) : null;
              const v = t ? t.venue : (manualPin?.venue ?? state.activeVenue);
              const s = t ? t.symbol : (manualPin?.symbol ?? state.activeSymbol);
              return handleRefreshPelosi(v, s);
            }}
          />

          {/* Closed Trades Ledger */}
          <section className="rounded-lg border border-[#334155] bg-[#0F1624] overflow-hidden">
            <div className="flex items-center justify-between border-b border-[#334155] px-4 py-3">
              <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
                Paper Trade Ledger
              </h2>
              <span className="text-xs font-mono tabular-nums text-slate-400">
                {state.trades.length} closed trades
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-[#334155] bg-[#090D16]/70 text-slate-400 font-medium">
                    <th className="px-4 py-2.5">Trade ID</th>
                    <th className="px-4 py-2.5">Strategy</th>
                    <th className="px-4 py-2.5">Symbol</th>
                    <th className="px-4 py-2.5">Side</th>
                    <th className="px-4 py-2.5 text-right">Qty</th>
                    <th className="px-4 py-2.5 text-right">Entry</th>
                    <th className="px-4 py-2.5 text-right">Exit</th>
                    <th className="px-4 py-2.5 text-right">Net PnL</th>
                    <th className="px-4 py-2.5 text-right">Stressed PnL</th>
                    <th className="px-4 py-2.5">Exit Reason</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#334155]/60 font-mono tabular-nums">
                  {state.trades.map((t) => (
                    <tr key={t.trade_id} className="hover:bg-[#090D16]/60">
                      <td className="px-4 py-2 text-[#f1f5f9]">{t.trade_id}</td>
                      <td className="px-4 py-2 text-slate-300">
                        {t.strategy_id} · {t.variant}
                      </td>
                      <td className="px-4 py-2 text-[#f1f5f9]">{t.symbol}</td>
                      <td
                        className={`px-4 py-2 font-semibold ${
                          t.side === 'LONG' ? 'text-[#34d399]' : 'text-[#fb7185]'
                        }`}
                      >
                        {t.side}
                      </td>
                      <td className="px-4 py-2 text-right text-slate-200">{t.qty}</td>
                      <td className="px-4 py-2 text-right text-slate-200">
                        {t.entry_price}
                      </td>
                      <td className="px-4 py-2 text-right text-slate-200">
                        {t.exit_price}
                      </td>
                      <td
                        className={`px-4 py-2 text-right font-semibold ${
                          t.net_pnl_usd >= 0 ? 'text-[#34d399]' : 'text-[#fb7185]'
                        }`}
                      >
                        {t.net_pnl_usd >= 0 ? '+' : ''}${t.net_pnl_usd.toFixed(2)}
                      </td>
                      <td
                        className={`px-4 py-2 text-right ${
                          t.stressed_net_pnl_usd >= 0
                            ? 'text-[#34d399]'
                            : 'text-[#fb7185]'
                        }`}
                      >
                        {t.stressed_net_pnl_usd >= 0 ? '+' : ''}$
                        {t.stressed_net_pnl_usd.toFixed(2)}
                      </td>
                      <td className="px-4 py-2 text-slate-400">{t.exit_reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}

      {activeTab === 'screener' && (
        <TechnicalScreener
          activeSymbol={
            autoFollow && (state.activeTarget ?? state.active_target)
              ? (state.activeTarget ?? state.active_target)!.symbol
              : (manualPin?.symbol ?? state.activeSymbol)
          }
          activeInterval={state.activeInterval}
          onSelectInstrument={(v, s, iv) => {
            setActiveTab('dashboard');
            void handleSelectInstrument(v, s, iv, true);
          }}
        />
      )}

      {activeTab === 'tape' && (
        <MarketTape
          tape={state.tape}
          quota={state.quota ?? []}
          activeVenue={state.activeVenue}
          activeSymbol={state.activeSymbol}
          onSelectInstrument={(v, s) => {
            void handleSelectInstrument(v, s);
            setActiveTab('dashboard');
          }}
        />
      )}

      {activeTab === 'darwin' && (
        <DarwinPanel
          strategies={state.darwinRegistry}
          agentWeights={state.agentWeights}
          empiricalMemory={state.empiricalMemory}
        />
      )}

      {activeTab === 'trace' && <TradeTrace events={state.events} fullView />}

      {activeTab === 'analyst' && (
        <AIAnalyst
          debates={state.debates}
          attribution={state.attribution}
          agentWeights={state.agentWeights}
          empiricalMemory={state.empiricalMemory}
        />
      )}
    </DashboardShell>
  );
}
