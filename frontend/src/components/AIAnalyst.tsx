import type {
  AgentWeightAdjustment,
  DebateEntry,
  EmpiricalMemorySummary,
  TradeAttributionRecord,
} from '../types/desk.ts';

interface AIAnalystProps {
  debates: DebateEntry[];
  attribution?: TradeAttributionRecord[];
  agentWeights?: AgentWeightAdjustment[];
  empiricalMemory?: EmpiricalMemorySummary;
}

export function AIAnalyst({
  debates,
  attribution = [],
  agentWeights = [],
  empiricalMemory,
}: AIAnalystProps) {
  return (
    <div className="space-y-4">
      {/* Empirical Performance Memory & Dynamic Signal Weights */}
      {empiricalMemory && (
        <section className="rounded-lg border border-[#334155] bg-[#0F1624] overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#334155] px-4 py-3">
            <div>
              <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
                Empirical Performance Memory &amp; Adaptive Signal Weights
              </h2>
              <p className="text-xs text-slate-300 mt-0.5">
                {empiricalMemory.summaryText}
              </p>
            </div>

            <div className="flex items-center gap-3 font-mono text-xs tabular-nums text-slate-400">
              <span>
                Regime:{' '}
                <strong
                  className={
                    empiricalMemory.currentRegime === 'TREND'
                      ? 'text-[#34d399]'
                      : 'text-amber-300'
                  }
                >
                  {empiricalMemory.currentRegime}
                </strong>
              </span>
              <span aria-hidden="true">·</span>
              <span>Sample {empiricalMemory.sampleSize} trades</span>
            </div>
          </div>

          {agentWeights.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-[#334155] bg-[#090D16]/60">
              {agentWeights.map((w) => {
                const statusColor =
                  w.status === 'DOWNWEIGHTED_30'
                    ? 'text-[#fb7185]'
                    : w.status === 'BOOSTED'
                      ? 'text-[#34d399]'
                      : 'text-[#38bdf8]';
                return (
                  <div key={w.signalFactor} className="p-3.5 space-y-1.5 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-[#f1f5f9]">
                        {w.label}
                      </span>
                      <span
                        className={`font-mono font-semibold tabular-nums ${statusColor}`}
                      >
                        {w.weightMultiplier.toFixed(2)}x
                        {w.status === 'DOWNWEIGHTED_30' ? ' (-30%)' : ''}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[11px] font-mono tabular-nums text-slate-400">
                      <span>Win Rate {(w.recentWinRate * 100).toFixed(0)}%</span>
                      <span>Streak Losses: {w.consecutiveLosses}</span>
                    </div>
                    <p className="text-[11px] text-slate-400 leading-relaxed">
                      {w.note}
                    </p>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      )}

      {/* Trade Attribution Ledger */}
      {attribution.length > 0 && (
        <section className="rounded-lg border border-[#334155] bg-[#0F1624] overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#334155] px-4 py-3">
            <div>
              <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
                Empirical Trade Attribution Ledger
              </h2>
              <p className="text-xs text-slate-400">
                Closed trade entry rationale, market regime (TREND vs CHOP), and winning/losing factor attribution persisted to SQLite
              </p>
            </div>
            <span className="text-xs font-mono tabular-nums text-slate-400">
              {attribution.length} attributed records
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[#334155] bg-[#090D16]/70 text-slate-400 font-medium">
                  <th className="px-4 py-2">Trade ID</th>
                  <th className="px-4 py-2">Symbol</th>
                  <th className="px-4 py-2">Strategy</th>
                  <th className="px-4 py-2">Regime</th>
                  <th className="px-4 py-2">Outcome</th>
                  <th className="px-4 py-2 text-right">Net PnL</th>
                  <th className="px-4 py-2">Entry Reason</th>
                  <th className="px-4 py-2">Attribution Factors</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#334155]/60">
                {attribution.slice(0, 12).map((rec) => (
                  <tr key={rec.trade_id} className="hover:bg-[#090D16]/60">
                    <td className="px-4 py-2 font-mono text-slate-300 whitespace-nowrap">
                      {rec.trade_id}
                    </td>
                    <td className="px-4 py-2 font-mono font-semibold text-[#f1f5f9] whitespace-nowrap">
                      {rec.symbol}
                    </td>
                    <td className="px-4 py-2 font-mono text-slate-300 whitespace-nowrap">
                      {rec.strategy_variant}
                    </td>
                    <td className="px-4 py-2 font-mono whitespace-nowrap">
                      <span
                        className={
                          rec.market_regime === 'TREND'
                            ? 'text-[#34d399]'
                            : 'text-amber-300'
                        }
                      >
                        {rec.market_regime}
                      </span>
                    </td>
                    <td
                      className={`px-4 py-2 font-mono font-semibold whitespace-nowrap ${
                        rec.outcome === 'WIN'
                          ? 'text-[#34d399]'
                          : 'text-[#fb7185]'
                      }`}
                    >
                      {rec.outcome}
                    </td>
                    <td
                      className={`px-4 py-2 text-right font-mono tabular-nums font-semibold whitespace-nowrap ${
                        rec.net_pnl_usd >= 0
                          ? 'text-[#34d399]'
                          : 'text-[#fb7185]'
                      }`}
                    >
                      {rec.net_pnl_usd >= 0 ? '+' : ''}$
                      {rec.net_pnl_usd.toFixed(2)}
                    </td>
                    <td className="px-4 py-2 text-slate-300 max-w-[260px]">
                      {rec.entry_reason}
                    </td>
                    <td className="px-4 py-2 text-slate-400 max-w-[300px]">
                      {rec.outcome === 'WIN'
                        ? rec.winning_factors
                        : rec.losing_factors}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Multi-Strategy Agent Debates & Counterfactual Feed */}
      <section className="rounded-lg border border-[#334155] bg-[#0F1624] overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#334155] px-4 py-3">
          <div>
            <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
              AI Analyst &amp; Multi-Strategy Debate Feed
            </h2>
            <p className="text-xs text-slate-400">
              Competing strategy comparisons (Breakout vs Mean Reversion vs Liquidity Sweep), Skeptic challenges, and counterfactual post-mortems
            </p>
          </div>

          <span className="text-xs font-mono tabular-nums text-slate-400">
            {debates.length} cycle debates recorded
          </span>
        </div>

        {debates.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-400">
            No cycle debates recorded yet. Click &ldquo;Run Paper Cycle&rdquo; to generate the first agent debate.
          </div>
        ) : (
          <div className="divide-y divide-[#334155]">
            {debates.map((d) => {
              const verdictColor =
                d.coordinatorVerdict === 'EXECUTE'
                  ? 'text-[#34d399]'
                  : d.coordinatorVerdict === 'VETOED'
                    ? 'text-[#fb7185]'
                    : 'text-amber-300';

              return (
                <article key={d.id} className="p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="font-mono font-semibold text-[#f1f5f9]">
                        {d.symbol}
                      </span>
                      <span className="text-slate-500" aria-hidden="true">
                        ·
                      </span>
                      <span className="text-slate-300">
                        {d.winningStrategy ?? d.setupType}
                      </span>
                      {d.marketRegime && (
                        <>
                          <span className="text-slate-500" aria-hidden="true">
                            ·
                          </span>
                          <span
                            className={`font-mono ${
                              d.marketRegime === 'TREND'
                                ? 'text-[#34d399]'
                                : 'text-amber-300'
                            }`}
                          >
                            {d.marketRegime}
                          </span>
                        </>
                      )}
                      <span className="text-slate-500" aria-hidden="true">
                        ·
                      </span>
                      <span
                        className={`font-mono font-semibold ${
                          d.direction === 'LONG'
                            ? 'text-[#34d399]'
                            : d.direction === 'SHORT'
                              ? 'text-[#fb7185]'
                              : 'text-slate-400'
                        }`}
                      >
                        {d.direction}
                      </span>
                      <span className="text-slate-500" aria-hidden="true">
                        ·
                      </span>
                      <span className="font-mono text-slate-400">
                        {new Date(d.timestamp_utc).toLocaleString()}
                      </span>
                    </div>

                    <div className="flex items-center gap-3 font-mono text-xs tabular-nums">
                      {typeof d.globalScore === 'number' && d.globalScore > 0 && (
                        <span className="text-[#38bdf8] font-semibold">
                          Score {d.globalScore.toFixed(1)}%
                        </span>
                      )}
                      <span className="text-slate-400">
                        Confluence {d.confidencePct}%
                      </span>
                      <span className={`font-semibold ${verdictColor}`}>
                        {d.coordinatorVerdict}
                      </span>
                    </div>
                  </div>

                  {/* Competing Strategy Evaluation Comparison (Hairline Divided) */}
                  {d.strategyEvaluations && d.strategyEvaluations.length > 0 && (
                    <div className="grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-[#334155]/70 rounded bg-[#090D16] text-xs">
                      {d.strategyEvaluations.map((ev) => (
                        <div
                          key={ev.variantKey}
                          className={`p-2.5 space-y-1 ${
                            ev.selected ? 'bg-[#38bdf8]/[0.06]' : ''
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span
                              className={`font-medium ${
                                ev.selected ? 'text-[#38bdf8]' : 'text-slate-300'
                              }`}
                            >
                              {ev.label}
                            </span>
                            <span className="font-mono tabular-nums text-[11px] text-slate-400">
                              {ev.selected ? 'SELECTED' : ev.direction}
                            </span>
                          </div>
                          <div className="flex items-center justify-between font-mono tabular-nums text-[11px] text-slate-400">
                            <span>
                              Score {ev.rawConfidence}% →{' '}
                              <strong className="text-[#f1f5f9]">
                                {ev.adjustedConfidence}%
                              </strong>
                            </span>
                            <span
                              className={
                                ev.weightMultiplier < 1
                                  ? 'text-[#fb7185]'
                                  : ev.weightMultiplier > 1
                                    ? 'text-[#34d399]'
                                    : 'text-slate-400'
                              }
                            >
                              {ev.weightMultiplier.toFixed(2)}x
                            </span>
                          </div>
                          <p className="text-[11px] text-slate-400 leading-snug">
                            {ev.rationale}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* 8-Agent Debate Columns (Borderless Tinted Surface with Hairline Dividers) */}
                  <div className="grid grid-cols-1 md:grid-cols-4 divide-y md:divide-y-0 md:divide-x divide-[#334155]/70 rounded bg-[#090D16] text-xs">
                    <div className="p-3">
                      <div className="font-medium text-slate-400 mb-1">
                        ScanCharts Thesis
                      </div>
                      <p className="text-slate-200 leading-relaxed">
                        {d.scoutThesis}
                      </p>
                    </div>

                    <div className="p-3">
                      <div className="font-medium text-slate-400 mb-1">
                        CrawlerNews &amp; SocialAsks AI
                      </div>
                      <p className="text-slate-200 leading-relaxed">
                        {d.crawlerHeadline ?? 'Monitoring session catalysts.'}{' '}
                        {d.socialMood ?? ''}
                      </p>
                    </div>

                    <div className="p-3">
                      <div className="font-medium text-slate-400 mb-1">
                        NewsBot &amp; BOSWaves ChartBot
                      </div>
                      <p className="text-slate-200 leading-relaxed">
                        {d.newsSentiment} {d.chartPattern}
                      </p>
                    </div>

                    <div className="p-3">
                      <div className="font-medium text-slate-400 mb-1">
                        VetAsks AI &amp; SizeMath
                      </div>
                      <p className="text-slate-200 leading-relaxed">
                        {d.skepticChallenge} {d.riskDecision}
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-300 border-t border-[#334155]/50 pt-2">
                    <span>
                      <strong className="text-slate-400 font-medium">
                        Counterfactual:
                      </strong>{' '}
                      {d.counterfactual}
                    </span>
                    <span className="text-slate-400">{d.learningNote}</span>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
