import {
  doublePrecision,
  integer,
  jsonb,
  pgTable,
  serial,
  text,
  timestamp,
} from 'drizzle-orm/pg-core';

export const users = pgTable('users', {
  id: serial('id').primaryKey(),
  uid: text('uid').notNull().unique(),
  email: text('email').notNull(),
  role: text('role').notNull().default('trader'),
  createdAt: timestamp('created_at').defaultNow().notNull(),
});

export const kvState = pgTable('kv_state', {
  key: text('key').primaryKey(),
  value: jsonb('value').notNull(),
  updatedAt: timestamp('updated_at').defaultNow().notNull(),
});

export const deskEvents = pgTable('desk_events', {
  id: serial('id').primaryKey(),
  timestampUtc: text('timestamp_utc').notNull(),
  eventType: text('event_type').notNull(),
  payload: jsonb('payload').notNull(),
  createdAt: timestamp('created_at').defaultNow().notNull(),
});

export const positions = pgTable('positions', {
  positionId: text('position_id').primaryKey(),
  venue: text('venue').notNull(),
  symbol: text('symbol').notNull(),
  side: text('side').notNull(),
  quantity: doublePrecision('quantity').notNull(),
  entryPrice: doublePrecision('entry_price').notNull(),
  markPrice: doublePrecision('mark_price').notNull(),
  stopPrice: doublePrecision('stop_price').notNull(),
  targetPrice: doublePrecision('target_price').notNull(),
  unrealizedPnlUsd: doublePrecision('unrealized_pnl_usd').notNull().default(0),
  bracketStatus: text('bracket_status').notNull().default('ACTIVE'),
  ownerUid: text('owner_uid'),
  openedAtUtc: text('opened_at_utc').notNull(),
});

export const trades = pgTable('trades', {
  tradeId: text('trade_id').primaryKey(),
  strategyId: text('strategy_id').notNull(),
  variant: text('variant').notNull(),
  symbol: text('symbol').notNull(),
  side: text('side').notNull(),
  qty: doublePrecision('qty').notNull(),
  entryPrice: doublePrecision('entry_price').notNull(),
  exitPrice: doublePrecision('exit_price').notNull(),
  netPnlUsd: doublePrecision('net_pnl_usd').notNull(),
  stressedNetPnlUsd: doublePrecision('stressed_net_pnl_usd').notNull(),
  exitReason: text('exit_reason').notNull(),
  ownerUid: text('owner_uid'),
  recordedAtUtc: text('recorded_at_utc').notNull(),
});

export const tradeAttribution = pgTable('trade_attribution', {
  id: serial('id').primaryKey(),
  tradeId: text('trade_id').notNull().unique(),
  symbol: text('symbol').notNull(),
  venue: text('venue').notNull(),
  strategyId: text('strategy_id').notNull(),
  strategyVariant: text('strategy_variant').notNull(),
  signalFactor: text('signal_factor').notNull(),
  marketRegime: text('market_regime').notNull(),
  entryReason: text('entry_reason').notNull(),
  outcome: text('outcome').notNull(),
  netPnlUsd: doublePrecision('net_pnl_usd').notNull(),
  winningFactors: text('winning_factors').notNull(),
  losingFactors: text('losing_factors').notNull(),
  recordedAtUtc: text('recorded_at_utc').notNull(),
});

export const simulationRuns = pgTable('simulation_runs', {
  id: serial('id').primaryKey(),
  runId: text('run_id').notNull().unique(),
  symbol: text('symbol').notNull(),
  venue: text('venue').notNull(),
  iterations: integer('iterations').notNull(),
  progressPct: integer('progress_pct').notNull().default(0),
  simConfidence: doublePrecision('sim_confidence').notNull().default(0),
  winRatePct: doublePrecision('win_rate_pct').notNull().default(0),
  expectedR: doublePrecision('expected_r').notNull().default(0),
  p95DrawdownPct: doublePrecision('p95_drawdown_pct').notNull().default(0),
  status: text('status').notNull().default('RUNNING'),
  createdAtUtc: text('created_at_utc').notNull(),
});

export const congressionalSignals = pgTable('congressional_signals', {
  id: serial('id').primaryKey(),
  symbol: text('symbol').notNull(),
  politician: text('politician').notNull(),
  party: text('party').notNull().default('UNKNOWN'),
  transactionType: text('transaction_type').notNull(),
  amountRange: text('amount_range').notNull(),
  transactionDate: text('transaction_date').notNull(),
  disclosureDate: text('disclosure_date').notNull(),
  source: text('source').notNull(),
  sentimentBias: text('sentiment_bias').notNull(),
  fetchedAtUtc: text('fetched_at_utc').notNull(),
});

export const bars = pgTable('bars', {
  id: serial('id').primaryKey(),
  venue: text('venue').notNull(),
  symbol: text('symbol').notNull(),
  interval: text('interval').notNull().default('15m'),
  timestampUtc: text('timestamp_utc').notNull(),
  open: doublePrecision('open').notNull(),
  high: doublePrecision('high').notNull(),
  low: doublePrecision('low').notNull(),
  close: doublePrecision('close').notNull(),
  volume: doublePrecision('volume').notNull(),
  source: text('source').notNull(),
});

export const quotaUsage = pgTable('quota_usage', {
  provider: text('provider').primaryKey(),
  dateUtc: text('date_utc').notNull(),
  callsUsed: integer('calls_used').notNull().default(0),
  dailyLimit: integer('daily_limit').notNull().default(100),
  lastCallUtc: text('last_call_utc'),
  lastStatus: text('last_status').notNull().default('READY'),
  lastError: text('last_error'),
});

