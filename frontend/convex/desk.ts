import { mutation, query } from './_generated/server';
import { v } from 'convex/values';

export const healthCheck = query({
  args: {},
  handler: async () => {
    return {
      ok: true,
      provider: 'convex',
      tsUtc: new Date().toISOString(),
    };
  },
});

export const insertEvent = mutation({
  args: {
    eventType: v.string(),
    timestampUtc: v.string(),
    payloadJson: v.string(),
  },
  handler: async (ctx, args) => {
    await ctx.db.insert('deskEvents', {
      eventType: args.eventType,
      timestampUtc: args.timestampUtc,
      payloadJson: args.payloadJson,
    });
    return { ok: true };
  },
});

export const listPositions = query({
  args: {},
  handler: async (ctx) => {
    const docs = await ctx.db
      .query('positions')
      .withIndex('by_opened')
      .order('desc')
      .take(100);
    return docs.map((d) => ({
      position_id: d.positionId,
      venue: d.venue,
      symbol: d.symbol,
      side: d.side,
      quantity: d.quantity,
      entry_price: d.entryPrice,
      mark_price: d.markPrice,
      stop_price: d.stopPrice,
      target_price: d.targetPrice,
      unrealized_pnl_usd: d.unrealizedPnlUsd,
      bracket_status: d.bracketStatus,
      opened_at_utc: d.openedAtUtc,
    }));
  },
});

export const listTrades = query({
  args: {
    limit: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const limit = Math.max(1, Math.min(500, args.limit ?? 100));
    const docs = await ctx.db
      .query('trades')
      .withIndex('by_recorded')
      .order('desc')
      .take(limit);
    return docs.map((d) => ({
      trade_id: d.tradeId,
      strategy_id: d.strategyId,
      variant: d.variant,
      symbol: d.symbol,
      side: d.side,
      qty: d.qty,
      entry_price: d.entryPrice,
      exit_price: d.exitPrice,
      net_pnl_usd: d.netPnlUsd,
      stressed_net_pnl_usd: d.stressedNetPnlUsd,
      exit_reason: d.exitReason,
      recorded_at_utc: d.recordedAtUtc,
    }));
  },
});

export const loadBars = query({
  args: {
    venue: v.string(),
    symbol: v.string(),
    interval: v.optional(v.string()),
    limit: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const interval = args.interval ?? '15m';
    const limit = Math.max(1, Math.min(1000, args.limit ?? 120));
    const docs = await ctx.db
      .query('bars')
      .withIndex('by_venue_symbol_interval_ts', (q) =>
        q.eq('venue', args.venue).eq('symbol', args.symbol).eq('interval', interval),
      )
      .order('asc')
      .take(limit);
    return docs.map((d) => ({
      timestamp_utc: d.timestampUtc,
      open: d.open,
      high: d.high,
      low: d.low,
      close: d.close,
      volume: d.volume,
      source: d.source,
    }));
  },
});

export const countBars = query({
  args: {
    venue: v.string(),
    symbol: v.string(),
  },
  handler: async (ctx, args) => {
    const stat = await ctx.db
      .query('barStats')
      .withIndex('by_venue_symbol', (q) =>
        q.eq('venue', args.venue).eq('symbol', args.symbol),
      )
      .unique();
    if (stat) return stat.count;
    const docs = await ctx.db
      .query('bars')
      .withIndex('by_venue_symbol', (q) =>
        q.eq('venue', args.venue).eq('symbol', args.symbol),
      )
      .collect();
    return docs.length;
  },
});

export const countBarsBatch = query({
  args: {
    pairs: v.array(
      v.object({
        venue: v.string(),
        symbol: v.string(),
      }),
    ),
  },
  handler: async (ctx, args) => {
    const stats = await ctx.db.query('barStats').collect();
    const map = new Map<string, number>();
    for (const s of stats) {
      map.set(`${s.venue}::${s.symbol}`, s.count);
    }
    return args.pairs.map((p) => ({
      venue: p.venue,
      symbol: p.symbol,
      count: map.get(`${p.venue}::${p.symbol}`) ?? 0,
    }));
  },
});

export const upsertBars = mutation({
  args: {
    venue: v.string(),
    symbol: v.string(),
    interval: v.string(),
    source: v.string(),
    rows: v.array(
      v.object({
        timestampUtc: v.string(),
        open: v.number(),
        high: v.number(),
        low: v.number(),
        close: v.number(),
        volume: v.number(),
      }),
    ),
  },
  handler: async (ctx, args) => {
    let inserted = 0;
    for (const row of args.rows) {
      const existing = await ctx.db
        .query('bars')
        .withIndex('by_venue_symbol_interval_ts', (q) =>
          q
            .eq('venue', args.venue)
            .eq('symbol', args.symbol)
            .eq('interval', args.interval)
            .eq('timestampUtc', row.timestampUtc),
        )
        .unique();
      if (!existing) {
        await ctx.db.insert('bars', {
          venue: args.venue,
          symbol: args.symbol,
          interval: args.interval,
          timestampUtc: row.timestampUtc,
          open: row.open,
          high: row.high,
          low: row.low,
          close: row.close,
          volume: row.volume,
          source: args.source,
        });
        inserted += 1;
      }
    }
    if (inserted > 0) {
      const stat = await ctx.db
        .query('barStats')
        .withIndex('by_venue_symbol', (q) =>
          q.eq('venue', args.venue).eq('symbol', args.symbol),
        )
        .unique();
      if (stat) {
        await ctx.db.patch(stat._id, { count: stat.count + inserted });
      } else {
        await ctx.db.insert('barStats', {
          venue: args.venue,
          symbol: args.symbol,
          count: inserted,
        });
      }
    }
    return { inserted };
  },
});

export const listTradeAttribution = query({
  args: {
    limit: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const limit = Math.max(1, Math.min(200, args.limit ?? 60));
    const docs = await ctx.db
      .query('tradeAttribution')
      .withIndex('by_recorded')
      .order('desc')
      .take(limit);
    return docs.map((d) => ({
      trade_id: d.tradeId,
      symbol: d.symbol,
      venue: d.venue,
      strategy_id: d.strategyId,
      strategy_variant: d.strategyVariant,
      signal_factor: d.signalFactor,
      market_regime: d.marketRegime,
      entry_reason: d.entryReason,
      outcome: d.outcome,
      net_pnl_usd: d.netPnlUsd,
      winning_factors: d.winningFactors,
      losing_factors: d.losingFactors,
      recorded_at_utc: d.recordedAtUtc,
    }));
  },
});

export const saveSimulationRun = mutation({
  args: {
    runId: v.string(),
    symbol: v.string(),
    venue: v.string(),
    iterations: v.number(),
    progressPct: v.number(),
    simConfidence: v.number(),
    winRatePct: v.number(),
    expectedR: v.number(),
    p95DrawdownPct: v.number(),
    status: v.string(),
    createdAtUtc: v.string(),
  },
  handler: async (ctx, args) => {
    const existing = await ctx.db
      .query('simulationRuns')
      .withIndex('by_run_id', (q) => q.eq('runId', args.runId))
      .unique();
    if (existing) {
      await ctx.db.patch(existing._id, {
        progressPct: args.progressPct,
        simConfidence: args.simConfidence,
        winRatePct: args.winRatePct,
        expectedR: args.expectedR,
        p95DrawdownPct: args.p95DrawdownPct,
        status: args.status,
      });
    } else {
      await ctx.db.insert('simulationRuns', args);
    }
    return { ok: true };
  },
});
