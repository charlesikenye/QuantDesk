import { defineSchema, defineTable } from 'convex/server';
import { v } from 'convex/values';

export default defineSchema({
  deskEvents: defineTable({
    eventType: v.string(),
    timestampUtc: v.string(),
    payloadJson: v.string(),
  }).index('by_timestamp', ['timestampUtc']),

  positions: defineTable({
    positionId: v.string(),
    venue: v.string(),
    symbol: v.string(),
    side: v.string(),
    quantity: v.number(),
    entryPrice: v.number(),
    markPrice: v.number(),
    stopPrice: v.number(),
    targetPrice: v.number(),
    unrealizedPnlUsd: v.number(),
    bracketStatus: v.string(),
    ownerUid: v.optional(v.string()),
    openedAtUtc: v.string(),
  })
    .index('by_position_id', ['positionId'])
    .index('by_opened', ['openedAtUtc']),

  trades: defineTable({
    tradeId: v.string(),
    strategyId: v.string(),
    variant: v.string(),
    symbol: v.string(),
    side: v.string(),
    qty: v.number(),
    entryPrice: v.number(),
    exitPrice: v.number(),
    netPnlUsd: v.number(),
    stressedNetPnlUsd: v.number(),
    exitReason: v.string(),
    ownerUid: v.optional(v.string()),
    recordedAtUtc: v.string(),
  })
    .index('by_trade_id', ['tradeId'])
    .index('by_recorded', ['recordedAtUtc']),

  tradeAttribution: defineTable({
    tradeId: v.string(),
    symbol: v.string(),
    venue: v.string(),
    strategyId: v.string(),
    strategyVariant: v.string(),
    signalFactor: v.string(),
    marketRegime: v.string(),
    entryReason: v.string(),
    outcome: v.string(),
    netPnlUsd: v.number(),
    winningFactors: v.string(),
    losingFactors: v.string(),
    recordedAtUtc: v.string(),
  }).index('by_recorded', ['recordedAtUtc']),

  simulationRuns: defineTable({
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
  }).index('by_run_id', ['runId']),

  bars: defineTable({
    venue: v.string(),
    symbol: v.string(),
    interval: v.string(),
    timestampUtc: v.string(),
    open: v.number(),
    high: v.number(),
    low: v.number(),
    close: v.number(),
    volume: v.number(),
    source: v.string(),
  })
    .index('by_venue_symbol', ['venue', 'symbol'])
    .index('by_venue_symbol_interval_ts', ['venue', 'symbol', 'interval', 'timestampUtc']),

  barStats: defineTable({
    venue: v.string(),
    symbol: v.string(),
    count: v.number(),
  }).index('by_venue_symbol', ['venue', 'symbol']),
});
