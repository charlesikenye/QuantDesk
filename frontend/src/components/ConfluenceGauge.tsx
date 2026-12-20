import { useState } from 'react';
import { Zap } from 'lucide-react';
import type { CycleProposal } from '../types/desk.ts';

interface ConfluenceGaugeProps {
  confluencePct: number;
  proposal: CycleProposal | null;
  killSwitchHalted: boolean;
  onExecuteConfluence: () => Promise<{ executed: boolean; reason: string }>;
}

export function ConfluenceGauge({
  confluencePct,
  proposal,
  killSwitchHalted,
  onExecuteConfluence,
}: ConfluenceGaugeProps) {
  const [feedback, setFeedback] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const clamped = Math.max(0, Math.min(100, confluencePct));
  const radius = 40;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (clamped / 100) * circumference;

  const canExecute = clamped >= 70 && !killSwitchHalted && Boolean(proposal);
  const ringColor =
    clamped >= 70 ? '#34d399' : clamped >= 40 ? '#38bdf8' : '#64748b';

  const handleExecute = async () => {
    setBusy(true);
    setFeedback(null);
    const res = await onExecuteConfluence();
    setFeedback(res.executed ? 'Paper fill routed.' : res.reason);
    setBusy(false);
  };

  return (
    <section className="rounded-lg border border-[#334155] bg-[#0F1624] flex flex-col justify-between p-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
          Confluence Gauge
        </h2>
        <span className="text-[11px] font-mono text-slate-400">
          Threshold ≥ 70%
        </span>
      </div>

      <div className="my-3 flex items-center gap-4">
        <div className="relative h-24 w-24 shrink-0">
          <svg viewBox="0 0 100 100" className="h-24 w-24 -rotate-90">
            <circle
              cx="50"
              cy="50"
              r={radius}
              fill="none"
              stroke="#1e293b"
              strokeWidth="8"
            />
            <circle
              cx="50"
              cy="50"
              r={radius}
              fill="none"
              stroke={ringColor}
              strokeWidth="8"
              strokeLinecap="round"
              strokeDasharray={circumference}
              strokeDashoffset={dashOffset}
              style={{ transition: 'stroke-dashoffset 220ms ease' }}
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center font-mono tabular-nums">
            <span className="text-lg font-bold text-[#f1f5f9]">{clamped}%</span>
            <span className="text-[10px] text-slate-400">VERDICT</span>
          </div>
        </div>

        <div className="min-w-0 flex-1 space-y-1 text-xs font-mono tabular-nums">
          {proposal ? (
            <>
              <div className="font-semibold text-[#f1f5f9] truncate">
                {proposal.side} {proposal.symbol}
              </div>
              <div className="text-slate-400">
                Qty {proposal.qty} @ {proposal.entryPrice}
              </div>
              <div className="text-slate-400">
                SL {proposal.stopPrice} · TP {proposal.targetPrice}
              </div>
            </>
          ) : (
            <div className="text-slate-400">
              Run a paper cycle to compute agent consensus.
            </div>
          )}
        </div>
      </div>

      <div className="space-y-1.5">
        <button
          type="button"
          disabled={!canExecute || busy}
          onClick={() => void handleExecute()}
          className="w-full inline-flex items-center justify-center gap-1.5 rounded-md bg-[#34d399] px-4 py-2 text-xs font-semibold text-[#090D16] transition-colors hover:bg-[#34d399]/90 disabled:bg-slate-800 disabled:text-slate-500 cursor-pointer"
        >
          <Zap className="h-3.5 w-3.5" />
          {busy ? 'Routing Order...' : 'EXECUTE'}
        </button>
        {feedback && (
          <div className="text-[11px] font-mono text-slate-300 truncate">
            {feedback}
          </div>
        )}
      </div>
    </section>
  );
}
