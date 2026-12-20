import { useMemo, useState } from 'react';
import type { DarwinStatus, DarwinStrategy } from '../types/desk.ts';

interface DarwinPerformanceChartProps {
  strategies: DarwinStrategy[];
}

type ChartMode = 'grouped' | 'quadrant';
type SortMetric = 'sharpe' | 'winRate' | 'dsr';

const STATUS_COLOR: Record<DarwinStatus, string> = {
  ALIVE: '#34d399',
  PAPER_EVALUATION: '#38bdf8',
  ON_NOTICE: '#fbbf24',
  DEAD: '#fb7185',
};

export function DarwinPerformanceChart({
  strategies,
}: DarwinPerformanceChartProps) {
  const [mode, setMode] = useState<ChartMode>('grouped');
  const [sortBy, setSortBy] = useState<SortMetric>('sharpe');
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  const sorted = useMemo(() => {
    const copy = [...strategies];
    copy.sort((a, b) => {
      if (sortBy === 'winRate') return b.winRate - a.winRate;
      if (sortBy === 'dsr') return b.dsrProbability - a.dsrProbability;
      return b.sharpeRatio - a.sharpeRatio;
    });
    return copy;
  }, [strategies, sortBy]);

  const activeStrategy =
    sorted.find((s) => s.strategy_id === hoveredId) ?? sorted[0] ?? null;

  // Sharpe axis bounds covering negative and positive values cleanly
  const sharpeMin = Math.min(-2, ...sorted.map((s) => Math.floor(s.sharpeRatio)));
  const sharpeMax = Math.max(3, ...sorted.map((s) => Math.ceil(s.sharpeRatio)));

  return (
    <section className="rounded-lg border border-[#334155] bg-[#0F1624] overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#334155] px-4 py-3">
        <div>
          <h2 className="font-display text-sm font-semibold text-[#f1f5f9]">
            Strategy Variant Performance Comparison
          </h2>
          <p className="text-xs text-slate-400">
            Win rate (%) vs annualized Sharpe ratio across evaluated strategy variants
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center rounded border border-[#334155] bg-[#090D16] p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setMode('grouped')}
              className={`px-2.5 py-1 rounded-sm transition-colors cursor-pointer whitespace-nowrap ${
                mode === 'grouped'
                  ? 'bg-[#38bdf8] text-[#090D16] font-semibold'
                  : 'text-slate-400 hover:text-[#f1f5f9]'
              }`}
            >
              Bar Comparison
            </button>
            <button
              type="button"
              onClick={() => setMode('quadrant')}
              className={`px-2.5 py-1 rounded-sm transition-colors cursor-pointer whitespace-nowrap ${
                mode === 'quadrant'
                  ? 'bg-[#38bdf8] text-[#090D16] font-semibold'
                  : 'text-slate-400 hover:text-[#f1f5f9]'
              }`}
            >
              Sharpe Quadrant
            </button>
          </div>

          {mode === 'grouped' && (
            <select
              aria-label="Sort strategy variants"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as SortMetric)}
              className="rounded border border-[#334155] bg-[#090D16] px-2.5 py-1.5 text-xs font-mono text-[#f1f5f9] focus:outline-none focus:border-[#38bdf8]"
            >
              <option value="sharpe">Sort: Sharpe Ratio</option>
              <option value="winRate">Sort: Win Rate</option>
              <option value="dsr">Sort: DSR Prob</option>
            </select>
          )}
        </div>
      </div>

      {/* Legend & Hovered Variant Summary Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#334155]/60 bg-[#090D16]/60 px-4 py-2 text-xs">
        <div className="flex items-center gap-4 text-slate-300">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-xs bg-[#38bdf8]" />
            <span>Win Rate (%)</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-xs bg-[#34d399]" />
            <span>Positive Sharpe</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-xs bg-[#fb7185]" />
            <span>Negative Sharpe</span>
          </span>
        </div>

        {activeStrategy && (
          <div className="flex flex-wrap items-center gap-3 font-mono tabular-nums">
            <span className="font-semibold text-[#f1f5f9]">
              {activeStrategy.strategy_id}
            </span>
            <span className="text-slate-400">{activeStrategy.variant}</span>
            <span className="text-[#38bdf8]">
              Win {(activeStrategy.winRate * 100).toFixed(1)}%
            </span>
            <span
              className={
                activeStrategy.sharpeRatio >= 0
                  ? 'text-[#34d399]'
                  : 'text-[#fb7185]'
              }
            >
              Sharpe {activeStrategy.sharpeRatio >= 0 ? '+' : ''}
              {activeStrategy.sharpeRatio.toFixed(2)}
            </span>
            <span className="text-slate-400">
              DSR {(activeStrategy.dsrProbability * 100).toFixed(1)}%
            </span>
          </div>
        )}
      </div>

      {sorted.length === 0 ? (
        <div className="p-8 text-center text-xs text-slate-400">
          No strategy variants available for comparison.
        </div>
      ) : mode === 'grouped' ? (
        <GroupedComparisonSvg
          strategies={sorted}
          sharpeMin={sharpeMin}
          sharpeMax={sharpeMax}
          hoveredId={hoveredId}
          onHover={setHoveredId}
        />
      ) : (
        <QuadrantPlotSvg
          strategies={sorted}
          sharpeMin={sharpeMin}
          sharpeMax={sharpeMax}
          hoveredId={hoveredId}
          onHover={setHoveredId}
        />
      )}
    </section>
  );
}

interface SubChartProps {
  strategies: DarwinStrategy[];
  sharpeMin: number;
  sharpeMax: number;
  hoveredId: string | null;
  onHover: (id: string | null) => void;
}

function GroupedComparisonSvg({
  strategies,
  sharpeMin,
  sharpeMax,
  hoveredId,
  onHover,
}: SubChartProps) {
  const width = 960;
  const height = 280;
  const padLeft = 56;
  const padRight = 56;
  const padTop = 24;
  const padBottom = 54;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const sharpeSpan = Math.max(sharpeMax - sharpeMin, 1);
  const yWin = (pct: number) => padTop + ((100 - pct) / 100) * plotH;
  const ySharpe = (sr: number) =>
    padTop + ((sharpeMax - sr) / sharpeSpan) * plotH;
  const sharpeZeroY = ySharpe(0);

  const groupW = plotW / Math.max(strategies.length, 1);
  const barW = Math.min(28, groupW * 0.24);
  const barGap = 6;

  return (
    <div className="p-3">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full h-auto select-none"
        role="img"
        aria-label="Grouped comparison of win rates and Sharpe ratios across strategy variants"
        onMouseLeave={() => onHover(null)}
      >
        {/* Left Y-axis: Win Rate (0% to 100%) */}
        {[0, 25, 50, 75, 100].map((pct) => {
          const y = yWin(pct);
          return (
            <g key={`win-${pct}`}>
              <line
                x1={padLeft}
                y1={y}
                x2={width - padRight}
                y2={y}
                stroke="#1e293b"
                strokeWidth="1"
              />
              <text
                x={padLeft - 8}
                y={y + 3.5}
                textAnchor="end"
                fill="#38bdf8"
                fontSize="10"
                fontFamily="JetBrains Mono, monospace"
              >
                {pct}%
              </text>
            </g>
          );
        })}

        {/* Right Y-axis: Sharpe Ratio ticks */}
        {Array.from({ length: sharpeMax - sharpeMin + 1 }, (_, i) => sharpeMin + i).map(
          (sr) => {
            const y = ySharpe(sr);
            return (
              <g key={`sr-${sr}`}>
                {sr === 0 && (
                  <line
                    x1={padLeft}
                    y1={y}
                    x2={width - padRight}
                    y2={y}
                    stroke="#475569"
                    strokeDasharray="4 3"
                    strokeWidth="1"
                  />
                )}
                <text
                  x={width - padRight + 8}
                  y={y + 3.5}
                  textAnchor="start"
                  fill={sr >= 0 ? '#34d399' : '#fb7185'}
                  fontSize="10"
                  fontFamily="JetBrains Mono, monospace"
                >
                  {sr > 0 ? `+${sr.toFixed(1)}` : sr.toFixed(1)}
                </text>
              </g>
            );
          },
        )}

        {/* Axis Titles */}
        <text
          x={padLeft}
          y={12}
          fill="#38bdf8"
          fontSize="10"
          fontWeight="600"
          fontFamily="DM Sans, sans-serif"
        >
          Win Rate (%)
        </text>
        <text
          x={width - padRight}
          y={12}
          textAnchor="end"
          fill="#34d399"
          fontSize="10"
          fontWeight="600"
          fontFamily="DM Sans, sans-serif"
        >
          Sharpe Ratio (0 dashed)
        </text>

        {/* Grouped Bars */}
        {strategies.map((s, idx) => {
          const cx = padLeft + (idx + 0.5) * groupW;
          const isHovered = hoveredId === s.strategy_id;
          const winPct = s.winRate * 100;
          const winTop = yWin(winPct);
          const winHeight = Math.max(2, padTop + plotH - winTop);

          const srY = ySharpe(s.sharpeRatio);
          const srTop = Math.min(srY, sharpeZeroY);
          const srHeight = Math.max(2, Math.abs(srY - sharpeZeroY));
          const srColor = s.sharpeRatio >= 0 ? '#34d399' : '#fb7185';

          return (
            <g
              key={s.strategy_id}
              onMouseEnter={() => onHover(s.strategy_id)}
              className="cursor-pointer"
            >
              <rect
                x={padLeft + idx * groupW + 4}
                y={padTop}
                width={groupW - 8}
                height={plotH}
                rx={4}
                fill={isHovered ? 'rgba(56, 189, 248, 0.06)' : 'transparent'}
              />

              {/* Win Rate Bar */}
              <rect
                x={cx - barW - barGap / 2}
                y={winTop}
                width={barW}
                height={winHeight}
                rx={2}
                fill="#38bdf8"
                fillOpacity={isHovered ? 1 : 0.85}
              />
              <text
                x={cx - barW / 2 - barGap / 2}
                y={winTop - 5}
                textAnchor="middle"
                fill="#38bdf8"
                fontSize="9.5"
                fontWeight="600"
                fontFamily="JetBrains Mono, monospace"
              >
                {winPct.toFixed(0)}%
              </text>

              {/* Sharpe Ratio Bar */}
              <rect
                x={cx + barGap / 2}
                y={srTop}
                width={barW}
                height={srHeight}
                rx={2}
                fill={srColor}
                fillOpacity={isHovered ? 1 : 0.85}
              />
              <text
                x={cx + barW / 2 + barGap / 2}
                y={s.sharpeRatio >= 0 ? srTop - 5 : srTop + srHeight + 11}
                textAnchor="middle"
                fill={srColor}
                fontSize="9.5"
                fontWeight="600"
                fontFamily="JetBrains Mono, monospace"
              >
                {s.sharpeRatio >= 0 ? '+' : ''}
                {s.sharpeRatio.toFixed(2)}
              </text>

              {/* X-Axis Labels */}
              <text
                x={cx}
                y={height - 26}
                textAnchor="middle"
                fill="#f1f5f9"
                fontSize="10.5"
                fontWeight="600"
                fontFamily="JetBrains Mono, monospace"
              >
                {s.strategy_id.replace('STRAT-', '')}
              </text>
              <text
                x={cx}
                y={height - 11}
                textAnchor="middle"
                fill={STATUS_COLOR[s.status]}
                fontSize="9.5"
                fontFamily="JetBrains Mono, monospace"
              >
                {s.variant}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

function QuadrantPlotSvg({
  strategies,
  sharpeMin,
  sharpeMax,
  hoveredId,
  onHover,
}: SubChartProps) {
  const width = 960;
  const height = 280;
  const padLeft = 58;
  const padRight = 34;
  const padTop = 24;
  const padBottom = 42;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const xMin = 20;
  const xMax = 90;
  const xFor = (winPct: number) =>
    padLeft +
    ((Math.max(xMin, Math.min(xMax, winPct)) - xMin) / (xMax - xMin)) * plotW;

  const sharpeSpan = Math.max(sharpeMax - sharpeMin, 1);
  const yFor = (sr: number) => padTop + ((sharpeMax - sr) / sharpeSpan) * plotH;

  return (
    <div className="p-3">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full h-auto select-none"
        role="img"
        aria-label="Scatter plot of win rate versus Sharpe ratio across strategy variants"
        onMouseLeave={() => onHover(null)}
      >
        {/* Gridlines */}
        {[20, 35, 50, 65, 80, 90].map((pct) => {
          const x = xFor(pct);
          return (
            <g key={`qx-${pct}`}>
              <line
                x1={x}
                y1={padTop}
                x2={x}
                y2={padTop + plotH}
                stroke={pct === 50 ? '#475569' : '#1e293b'}
                strokeDasharray={pct === 50 ? '4 3' : undefined}
              />
              <text
                x={x}
                y={height - 16}
                textAnchor="middle"
                fill="#94a3b8"
                fontSize="10"
                fontFamily="JetBrains Mono, monospace"
              >
                {pct}% Win
              </text>
            </g>
          );
        })}

        {Array.from({ length: sharpeMax - sharpeMin + 1 }, (_, i) => sharpeMin + i).map(
          (sr) => {
            const y = yFor(sr);
            return (
              <g key={`qy-${sr}`}>
                <line
                  x1={padLeft}
                  y1={y}
                  x2={width - padRight}
                  y2={y}
                  stroke={sr === 1 || sr === 0 ? '#475569' : '#1e293b'}
                  strokeDasharray={sr === 1 || sr === 0 ? '4 3' : undefined}
                />
                <text
                  x={padLeft - 8}
                  y={y + 3.5}
                  textAnchor="end"
                  fill="#94a3b8"
                  fontSize="10"
                  fontFamily="JetBrains Mono, monospace"
                >
                  {sr.toFixed(1)}
                </text>
              </g>
            );
          },
        )}

        {/* Target Quadrant Highlight (>50% Win & Sharpe > 1.0) */}
        <rect
          x={xFor(50)}
          y={padTop}
          width={Math.max(0, xFor(xMax) - xFor(50))}
          height={Math.max(0, yFor(1) - padTop)}
          fill="#34d399"
          fillOpacity="0.05"
        />
        <text
          x={xFor(xMax) - 8}
          y={padTop + 14}
          textAnchor="end"
          fill="#34d399"
          fontSize="10"
          fontFamily="DM Sans, sans-serif"
        >
          Target Zone (Win &gt; 50% · Sharpe &gt; 1.0)
        </text>

        {/* Points */}
        {strategies.map((s) => {
          const cx = xFor(s.winRate * 100);
          const cy = yFor(s.sharpeRatio);
          const color = STATUS_COLOR[s.status];
          const isHovered = hoveredId === s.strategy_id;
          const r = 6 + s.dsrProbability * 6;

          return (
            <g
              key={s.strategy_id}
              onMouseEnter={() => onHover(s.strategy_id)}
              className="cursor-pointer"
            >
              <circle
                cx={cx}
                cy={cy}
                r={r}
                fill={color}
                fillOpacity={isHovered ? 0.95 : 0.72}
                stroke={isHovered ? '#f1f5f9' : color}
                strokeWidth={isHovered ? 2 : 1.2}
              />
              <text
                x={cx}
                y={cy - r - 5}
                textAnchor="middle"
                fill="#f1f5f9"
                fontSize="10"
                fontWeight="600"
                fontFamily="JetBrains Mono, monospace"
              >
                {s.strategy_id.replace('STRAT-', '')} ({s.variant})
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
