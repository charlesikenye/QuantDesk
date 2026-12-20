import type { OrderBookSnapshot } from '../types/desk.ts';

interface OrderBookProps {
  book: OrderBookSnapshot | null;
  l2Connected: boolean;
  activeSymbol: string;
}

function formatPrice(val: number): string {
  if (val >= 1000) return val.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (val >= 10) return val.toFixed(2);
  return val.toFixed(4);
}

export function OrderBook({ book, l2Connected, activeSymbol }: OrderBookProps) {
  const bids = book?.bids.slice(0, 7) ?? [];
  const asks = book?.asks.slice(0, 7).reverse() ?? [];

  return (
    <section className="rounded-lg border border-[#334155] bg-[#0F1624] flex flex-col h-full">
      <div className="flex items-center justify-between gap-2 border-b border-[#334155] px-4 py-2.5">
        <div className="flex items-center gap-2 min-w-0">
          <h2 className="font-display text-sm font-semibold text-[#f1f5f9] whitespace-nowrap">
            Order Book
          </h2>
          <span className="text-xs font-mono text-slate-400 truncate">
            {book?.symbol ?? activeSymbol}
          </span>
        </div>

        <div className="flex items-center gap-2 text-[11px] font-mono tabular-nums whitespace-nowrap shrink-0">
          <span className="text-slate-400">
            Spread{' '}
            <strong className="text-[#38bdf8]">
              {book ? `${book.spreadBps.toFixed(2)} bps` : '--'}
            </strong>
          </span>
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              l2Connected ? 'bg-[#34d399]' : 'bg-slate-500'
            }`}
            title={l2Connected ? 'L2 WebSocket active' : 'L2 connecting'}
          />
        </div>
      </div>

      <div className="grid grid-cols-3 px-4 py-1.5 text-[11px] font-medium text-slate-400 border-b border-[#334155]/60">
        <span>Price</span>
        <span className="text-right">Size</span>
        <span className="text-right">Total</span>
      </div>

      <div className="flex-1 flex flex-col justify-between py-1 font-mono text-xs tabular-nums">
        {!activeSymbol ? (
          <div className="flex-1 flex items-center justify-center py-8 text-xs text-slate-400 font-mono">
            Awaiting Scout lead...
          </div>
        ) : !book ? (
          <div className="flex-1 flex items-center justify-center py-8 text-xs text-slate-400">
            Streaming L2 depth...
          </div>
        ) : (
          <>
            <div className="space-y-0.5 px-2">
              {asks.map((lvl, i) => (
                <div
                  key={`ask-${i}`}
                  className="relative grid grid-cols-3 items-center px-2 py-0.5 rounded-sm overflow-hidden"
                >
                  <div
                    className="absolute inset-y-0 right-0 bg-[#fb7185]/12 pointer-events-none"
                    style={{ width: `${lvl.depthPct}%` }}
                  />
                  <span className="relative text-[#fb7185]">
                    {formatPrice(lvl.price)}
                  </span>
                  <span className="relative text-right text-slate-200">
                    {lvl.size}
                  </span>
                  <span className="relative text-right text-slate-400">
                    {lvl.total}
                  </span>
                </div>
              ))}
            </div>

            <div className="my-1.5 mx-2 flex items-center justify-between border-y border-[#334155] bg-[#090D16] px-2.5 py-1.5 text-xs">
              <span className="text-[#34d399]">
                Bid {formatPrice(book.bestBid)}
              </span>
              <span className="text-slate-300 font-semibold">
                Mid {formatPrice(book.midPrice)}
              </span>
              <span className="text-[#fb7185]">
                Ask {formatPrice(book.bestAsk)}
              </span>
            </div>

            <div className="space-y-0.5 px-2">
              {bids.map((lvl, i) => (
                <div
                  key={`bid-${i}`}
                  className="relative grid grid-cols-3 items-center px-2 py-0.5 rounded-sm overflow-hidden"
                >
                  <div
                    className="absolute inset-y-0 right-0 bg-[#34d399]/12 pointer-events-none"
                    style={{ width: `${lvl.depthPct}%` }}
                  />
                  <span className="relative text-[#34d399]">
                    {formatPrice(lvl.price)}
                  </span>
                  <span className="relative text-right text-slate-200">
                    {lvl.size}
                  </span>
                  <span className="relative text-right text-slate-400">
                    {lvl.total}
                  </span>
                </div>
              ))}
            </div>
          </>
        )}
      </div>

      <div className="border-t border-[#334155] px-4 py-1.5 flex items-center justify-between text-[11px] text-slate-400 font-mono">
        <span className="truncate">{book?.source ?? 'L2 Feed'}</span>
        <span>
          {book ? new Date(book.timestamp_utc).toLocaleTimeString() : '--:--:--'}
        </span>
      </div>
    </section>
  );
}
