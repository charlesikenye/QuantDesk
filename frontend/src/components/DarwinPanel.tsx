import type {
  AgentWeightAdjustment,
  DarwinStatus,
  DarwinStrategy,
  EmpiricalMemorySummary,
} from '../types/desk.ts';
import { DarwinPerformanceChart } from './DarwinPerformanceChart.tsx';

interface DarwinPanelProps {
  strategies: DarwinStrategy[];
  agentWeights?: AgentWeightAdjustment[];
  empiricalMemory?: EmpiricalMemorySummary;
}

const STATUS_CLASS: Record<DarwinStatus, string> = {
  ALIVE: 'text-[#34d399]',
  PAPER_EVALUATION: 'text-[#38bdf8]',
  ON_NOTICE: 'text-amber-300',
  DEAD: 'text-[#fb7185]',
};

export function DarwinPanel({
  strategies,
  agentWeights = [],
  empiricalMemory,
}: DarwinPanelProps) {
  return (
    <div className="space-y-4">
      {empiricalMemory && (
        <section className="rounded-lg border border-[#334155] bg-[#0F1624] overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#334155] px-4 py-3">
            <div>
              <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
                Empirical Feedback &amp; Dynamic Weight Calibration
              </h2>
              <p className="text-xs text-slate-300 mt-0.5">
                {empiricalMemory.summaryText}
              </p>
            </div>
            <span className="text-xs font-mono tabular-nums text-slate-400">
              Regime {empiricalMemory.currentRegime} · Preferred{' '}
              <strong className="text-[#38bdf8]">
                {empiricalMemory.preferredStrategy}
              </strong>
            </span>
          </div>

          {agentWeights.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-[#334155] bg-[#090D16]/60">
              {agentWeights.map((w) => (
                <div key={w.signalFactor} className="p-3 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-[#f1f5f9]">{w.label}</span>
                    <span
                      className={`font-mono tabular-nums font-semibold ${
                        w.status === 'DOWNWEIGHTED_30'
                          ? 'text-[#fb7185]'
                          : w.status === 'BOOSTED'
                            ? 'text-[#34d399]'
                            : 'text-[#38bdf8]'
                      }`}
                    >
                      {w.weightMultiplier.toFixed(2)}x
                    </span>
                  </div>
                  <div className="flex items-center justify-between font-mono tabular-nums text-[11px] text-slate-400">
                    <span>Win Rate {(w.recentWinRate * 100).toFixed(0)}%</span>
                    <span>Consecutive Losses: {w.consecutiveLosses}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      <DarwinPerformanceChart strategies={strategies} />

      <section className="rounded-lg border border-[#334155] bg-[#0F1624] overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#334155] px-4 py-3">
          <div>
            <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
              Darwin Protocol Registry
            </h2>
            <p className="text-xs text-slate-400">
              Statistical graduation gate: 100 closed trades · 60 calendar days · 95% Bootstrap CI &gt; $0 · Deflated Sharpe Ratio
            </p>
          </div>

          <span className="text-xs font-mono tabular-nums text-slate-400">
            {strategies.filter((s) => s.status === 'ALIVE').length} ALIVE ·{' '}
            {strategies.filter((s) => s.status === 'DEAD').length} DEAD
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#334155] bg-[#090D16]/70 text-slate-400 font-medium">
                <th className="px-4 py-2.5">Strategy ID</th>
                <th className="px-4 py-2.5">Variant</th>
                <th className="px-4 py-2.5">Symbol</th>
                <th className="px-4 py-2.5">Darwin Status</th>
                <th className="px-4 py-2.5 text-right">Trades</th>
                <th className="px-4 py-2.5 text-right">Days</th>
                <th className="px-4 py-2.5 text-right">Win Rate</th>
                <th className="px-4 py-2.5 text-right">Sharpe</th>
                <th className="px-4 py-2.5 text-right">Mean Net PnL</th>
                <th className="px-4 py-2.5 text-right">95% CI Low</th>
                <th className="px-4 py-2.5 text-right">DSR Prob</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#334155]/60 font-mono tabular-nums">
              {strategies.map((s) => (
                <tr key={s.strategy_id} className="hover:bg-[#090D16]/60">
                  <td className="px-4 py-2.5 font-semibold text-[#f1f5f9] whitespace-nowrap">
                    {s.strategy_id}
                  </td>
                  <td className="px-4 py-2.5 text-slate-300 whitespace-nowrap">
                    {s.variant}
                  </td>
                  <td className="px-4 py-2.5 text-slate-200 whitespace-nowrap">
                    {s.symbol}
                  </td>
                  <td
                    className={`px-4 py-2.5 font-semibold whitespace-nowrap ${STATUS_CLASS[s.status]}`}
                  >
                    {s.status}
                  </td>
                  <td className="px-4 py-2.5 text-right text-slate-200">
                    {s.tradesCompleted} / {s.tradesRequired}
                  </td>
                  <td className="px-4 py-2.5 text-right text-slate-300">
                    {s.daysElapsed} / {s.daysRequired}
                  </td>
                  <td className="px-4 py-2.5 text-right text-[#38bdf8]">
                    {(s.winRate * 100).toFixed(1)}%
                  </td>
                  <td
                    className={`px-4 py-2.5 text-right font-semibold ${
                      s.sharpeRatio >= 0 ? 'text-[#34d399]' : 'text-[#fb7185]'
                    }`}
                  >
                    {s.sharpeRatio >= 0 ? '+' : ''}
                    {s.sharpeRatio.toFixed(2)}
                  </td>
                  <td
                    className={`px-4 py-2.5 text-right ${
                      s.meanNetPnlUsd >= 0 ? 'text-[#34d399]' : 'text-[#fb7185]'
                    }`}
                  >
                    {s.meanNetPnlUsd >= 0 ? '+' : ''}${s.meanNetPnlUsd.toFixed(2)}
                  </td>
                  <td
                    className={`px-4 py-2.5 text-right ${
                      s.ciLowUsd > 0 ? 'text-[#34d399]' : 'text-[#fb7185]'
                    }`}
                  >
                    {s.ciLowUsd >= 0 ? '+' : ''}${s.ciLowUsd.toFixed(2)}
                  </td>
                  <td
                    className={`px-4 py-2.5 text-right font-semibold ${
                      s.dsrProbability >= 0.65
                        ? 'text-[#34d399]'
                        : s.dsrProbability >= 0.35
                          ? 'text-amber-300'
                          : 'text-[#fb7185]'
                    }`}
                  >
                    {(s.dsrProbability * 100).toFixed(1)}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
