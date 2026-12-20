export type AgentId =
  | 'scout'
  | 'crawler'
  | 'social_ai'
  | 'newsbot'
  | 'chartbot'
  | 'skeptic'
  | 'risk_pm'
  | 'coordinator';

export type AgentNodeState =
  | 'idle'
  | 'thinking'
  | 'arguing'
  | 'verdict'
  | 'vetoed';

export interface AgentInfo {
  id: AgentId;
  name: string;
  role: string;
  state: AgentNodeState;
  confidence: number;
  summary: string;
  verdict: string;
  lastUpdatedUtc: string;
}

export type MarketVenueId =
  | 'crypto_spot'
  | 'crypto_perp'
  | 'forex'
  | 'metals'
  | 'us_equities'
  | 'us_indices'
  | 'nse_kenya';

export type SessionState = 'OPEN' | 'POST_CLOSE' | 'CLOSED';

export type SessionBadge = 'LIVE' | 'CLOSED' | 'NO_FEED';

export type AdapterHealthStatus = 'LIVE' | 'CACHED' | 'INSUFFICIENT' | 'OFFLINE';

export type StochasticZone = 'OVERSOLD' | 'OVERBOUGHT' | 'NEUTRAL' | 'INSUFFICIENT';

export type StochasticSignal =
  | 'BULLISH_EXIT_CROSS'
  | 'BEARISH_EXIT_CROSS'
  | 'PINNED_OVERSOLD'
  | 'PINNED_OVERBOUGHT'
  | 'EARLY_BULL'
  | 'EARLY_BEAR'
  | 'NEUTRAL'
  | 'NO_DATA';

export interface StochasticSnapshot {
  periodK: number;
  smoothK: number;
  periodD: number;
  k: number;
  d: number;
  prevK: number;
  prevD: number;
  separation: number;
  angle: number;
  zone: StochasticZone;
  signal: StochasticSignal;
  dontEnterYet: boolean;
  sufficientBars: boolean;
}

export interface TapeEntry {
  venue: MarketVenueId;
  venueLabel: string;
  symbol: string;
  name: string;
  sessionState: SessionState;
  sessionBadge?: SessionBadge;
  sessionWindow?: string;
  sessionReason?: string;
  adapterStatus: AdapterHealthStatus;
  lastPrice: number;
  changePct: number;
  bid: number;
  ask: number;
  spreadBps: number;
  barCount: number;
  gapCount: number;
  eligible: boolean;
  eligibilityReason: string;
  source: string;
  lastBarUtc: string;
}

export interface QuotaEntry {
  provider: string;
  dateUtc: string;
  callsUsed: number;
  dailyLimit: number;
  remaining: number;
  lastCallUtc: string | null;
  lastStatus: string;
  lastError: string | null;
}

export interface CandleBar {
  venue: MarketVenueId;
  symbol: string;
  interval: string;
  timestamp_utc: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  vwap: number;
  alma: number;
  almaUpper: number;
  almaLower: number;
  slopeScore?: number;
  conviction?: number;
  trendState?: 'BULLISH' | 'BEARISH' | 'NEUTRAL';
  isPivotHigh: boolean;
  isPivotLow: boolean;
  liquidityZoneHigh: number | null;
  liquidityZoneLow: number | null;
  source: string;
}

export type BosWavesTrendState = 'BULLISH' | 'BEARISH' | 'NEUTRAL';
export type MarketRegime = 'TREND' | 'CHOP';

export interface BosWavesTargetLevel {
  multiple: number;
  label: string;
  price: number;
  approaching: boolean;
}

export interface BosWavesProjection {
  venue: MarketVenueId;
  symbol: string;
  interval: string;
  direction: 'LONG' | 'SHORT' | 'FLAT';
  trendState: BosWavesTrendState;
  regime: MarketRegime;
  alma: number;
  devUpper: number;
  devLower: number;
  atr: number;
  slopeScore: number;
  conviction: number;
  entryPrice: number;
  stopPrice: number;
  stopDistance: number;
  riskRewardT1: number;
  riskRewardT2: number;
  extendBars: number;
  targets: BosWavesTargetLevel[];
}

export type ScreenerRating =
  | 'Strong Buy'
  | 'Buy'
  | 'Neutral'
  | 'Sell'
  | 'Strong Sell'
  | 'CLOSED'
  | 'NO_FEED';

export interface ScreenerRow {
  venue: MarketVenueId;
  venueLabel: string;
  symbol: string;
  name: string;
  sector?: string;
  interval: string;
  lastPrice: number;
  changePct: number;
  rsi14: number | null;
  macdLine: number;
  macdSignal: number;
  macdHistogram: number;
  macdStatus: 'BULLISH' | 'BEARISH';
  emaTrend: 'UPTREND' | 'DOWNTREND' | 'SIDEWAYS';
  rvol: number;
  rating: ScreenerRating;
  conviction: number;
  globalScore?: number;
  turnoverUsd?: number;
  spreadBps?: number;
  estimatedRR?: number;
  executable?: boolean;
  vetoReason?: string;
  sessionState?: SessionState;
  sessionBadge?: SessionBadge;
  sessionWindow?: string;
  sessionReason?: string;
  stochastic?: StochasticSnapshot | null;
  trendState: BosWavesTrendState;
  slopeScore: number;
  atr: number;
  barCount: number;
  adapterStatus: AdapterHealthStatus;
  boswaves: BosWavesProjection | null;
}

export interface FeatureVector {
  almaSlope: number;
  rsi14: number;
  rvol: number;
  conviction: number;
  depthImbalance: number;
  spreadBps: number;
  turnoverUsd: number;
  regime: MarketRegime;
}

export interface SentimentVector {
  headlineCount: number;
  moodScore: number; // -1.0 to +1.0
  moodLabel: 'BULLISH' | 'NEUTRAL' | 'BEARISH';
  topHeadline: string;
}

export interface OrderBookLevel {
  price: number;
  size: number;
  total: number;
  depthPct: number;
}

export interface OrderBookSnapshot {
  venue: MarketVenueId;
  symbol: string;
  bestBid: number;
  bestAsk: number;
  midPrice: number;
  spreadBps: number;
  bids: OrderBookLevel[];
  asks: OrderBookLevel[];
  timestamp_utc: string;
  source: string;
}

export interface PositionRecord {
  position_id: string;
  venue: MarketVenueId;
  symbol: string;
  side: 'LONG' | 'SHORT';
  quantity: number;
  entry_price: number;
  mark_price: number;
  stop_price: number;
  target_price: number;
  unrealized_pnl_usd: number;
  opened_at_utc: string;
}

export interface TradeRecord {
  trade_id: string;
  strategy_id: string;
  variant: string;
  symbol: string;
  side: 'LONG' | 'SHORT';
  qty: number;
  entry_price: number;
  exit_price: number;
  net_pnl_usd: number;
  stressed_net_pnl_usd: number;
  exit_reason: string;
  recorded_at_utc: string;
}

export interface DeskEvent {
  id: number;
  timestamp_utc: string;
  event_type: string;
  payload: Record<string, unknown>;
}

export type DarwinStatus =
  | 'PAPER_EVALUATION'
  | 'ALIVE'
  | 'ON_NOTICE'
  | 'DEAD';

export interface DarwinStrategy {
  strategy_id: string;
  variant: string;
  venue: MarketVenueId;
  symbol: string;
  status: DarwinStatus;
  tradesCompleted: number;
  tradesRequired: number;
  daysElapsed: number;
  daysRequired: number;
  winRate: number;
  sharpeRatio: number;
  meanNetPnlUsd: number;
  ciLowUsd: number;
  ciHighUsd: number;
  dsrProbability: number;
}

export type StrategyVariantKey = 'BREAKOUT' | 'MEAN_REVERSION' | 'LIQ_SWEEP';

export interface StrategyEvaluation {
  variantKey: StrategyVariantKey;
  label: string;
  strategyId: string;
  direction: 'LONG' | 'SHORT' | 'FLAT';
  rawConfidence: number;
  adjustedConfidence: number;
  weightMultiplier: number;
  fitScore: number;
  rationale: string;
  selected: boolean;
}

export interface TradeAttributionRecord {
  id?: number;
  trade_id: string;
  symbol: string;
  venue: MarketVenueId;
  strategy_id: string;
  strategy_variant: StrategyVariantKey;
  signal_factor: string;
  market_regime: MarketRegime;
  entry_reason: string;
  outcome: 'WIN' | 'LOSS';
  net_pnl_usd: number;
  winning_factors: string;
  losing_factors: string;
  recorded_at_utc: string;
}

export interface AgentWeightAdjustment {
  signalFactor: string;
  label: string;
  strategyVariant: StrategyVariantKey;
  regime: MarketRegime;
  consecutiveLosses: number;
  recentTrades: number;
  recentWinRate: number;
  weightMultiplier: number;
  status: 'NOMINAL' | 'DOWNWEIGHTED_30' | 'BOOSTED';
  note: string;
}

export interface EmpiricalMemorySummary {
  currentRegime: MarketRegime;
  sampleSize: number;
  breakoutWinRate: number;
  meanReversionWinRate: number;
  liqSweepWinRate: number;
  preferredStrategy: StrategyVariantKey;
  summaryText: string;
}

export interface RiskState {
  startingEquityUsd: number;
  equityUsd: number;
  cashUsd: number;
  realizedPnlUsd: number;
  unrealizedPnlUsd: number;
  dailyPnlUsd: number;
  dailyLossPct: number;
  weeklyLossPct: number;
  peakEquityUsd: number;
  drawdownPct: number;
  openPositionCount: number;
  maxConcurrentPositions: number;
  tradesThisSession: number;
  maxTradesPerSession: number;
  consecutiveLosses: number;
  consecutiveLossLockout: number;
  maxRiskPerTradePct: number;
  dailyLossLimitPct: number;
  weeklyLossLimitPct: number;
  maxDrawdownPct: number;
  maxSinglePositionExposurePct: number;
  maxSectorExposurePct: number;
  killSwitchArmed: boolean;
  killSwitchHalted: boolean;
  killSwitchReason: string | null;
}

export interface DebateEntry {
  id: string;
  timestamp_utc: string;
  venue: MarketVenueId;
  symbol: string;
  setupType: string;
  direction: 'LONG' | 'SHORT' | 'FLAT';
  marketRegime?: MarketRegime;
  winningStrategy?: string;
  strategyEvaluations?: StrategyEvaluation[];
  scoutThesis: string;
  crawlerHeadline?: string;
  socialMood?: string;
  newsSentiment: string;
  chartPattern: string;
  skepticChallenge: string;
  riskDecision: string;
  coordinatorVerdict: 'EXECUTE' | 'SKIP' | 'VETOED';
  counterfactual: string;
  learningNote: string;
  confidencePct: number;
  globalScore?: number;
}

export interface CycleProposal {
  venue: MarketVenueId;
  symbol: string;
  side: 'LONG' | 'SHORT';
  entryPrice: number;
  stopPrice: number;
  targetPrice: number;
  qty: number;
  setupType: string;
  strategyId: string;
  variant: string;
  strategyVariantKey?: StrategyVariantKey;
  signalFactor?: string;
  marketRegime?: MarketRegime;
  confluencePct: number;
  readyToExecute: boolean;
}

export interface VenueAgentActivity {
  venue: MarketVenueId;
  venueLabel: string;
  symbol: string;
  sector?: string;
  barCount: number;
  globalScore?: number;
  turnoverUsd?: number;
  spreadBps?: number;
  scoutState: AgentNodeState;
  scoutVerdict: string;
  skepticVerdict: string;
  coordinatorVerdict: 'EXECUTE' | 'SKIP' | 'VETOED';
  selectedStrategy?: string;
  summary: string;
  updatedUtc: string;
}

export type ExecutionMode = 'PAPER' | 'LIVE';

export type HuntStatus =
  | 'IDLE'
  | 'SCANNING'
  | 'DEEP_DIVE'
  | 'VETOED'
  | 'CLEARED'
  | 'EXECUTING'
  | 'CRITICAL_FAILURE';

export interface HuntLead {
  venue: MarketVenueId;
  venueLabel: string;
  symbol: string;
  name: string;
  sector?: string;
  score: number;
  rvol: number;
  rsi14: number | null;
  stochSignal: string;
  sessionBadge: 'LIVE' | 'CLOSED' | 'NO_FEED';
  turnoverUsd: number;
  changePct: number;
  reason: string;
}

export interface HuntingTarget {
  venue: MarketVenueId;
  venueLabel: string;
  symbol: string;
  name: string;
  score: number;
  tier: 1 | 2 | 3 | 4;
  status: HuntStatus;
}

export interface PelosiDisclosure {
  symbol: string;
  politician: string;
  party: string;
  transactionType: 'PURCHASE' | 'SALE' | 'OTHER';
  amountRange: string;
  transactionDate: string;
  disclosureDate: string;
  source: string;
}

export interface PelosiContext {
  symbol: string;
  status: 'MATCHED' | 'NO_DISCLOSURES' | 'NOT_APPLICABLE' | 'UPSTREAM_UNAVAILABLE';
  bias: 'BULLISH' | 'BEARISH' | 'NEUTRAL';
  weightDelta: number;
  tradeCount: number;
  purchaseCount: number;
  saleCount: number;
  summary: string;
  disclosures: PelosiDisclosure[];
  fetchedAtUtc: string;
}

export interface TimeMachineResult {
  runId: string;
  symbol: string;
  venue: MarketVenueId;
  side: 'LONG' | 'SHORT';
  iterations: number;
  progressPct: number;
  status: 'IDLE' | 'RUNNING' | 'COMPLETE' | 'INSUFFICIENT_BARS' | 'ERROR';
  simConfidence: number;
  winRatePct: number;
  expectedR: number;
  p95DrawdownPct: number;
  medianFinalPrice: number;
  passedGate: boolean;
  requiredMinConfidence: number;
  sampleBars: number;
  updatedAtUtc: string;
}

export interface EntryMonitorState {
  status: 'IDLE' | 'WATCHING' | 'ENTRY_READY' | 'TRIGGERED' | 'DISARMED';
  symbol: string;
  venue: MarketVenueId | null;
  side: 'LONG' | 'SHORT' | null;
  triggerPrice: number | null;
  lastPrice: number | null;
  vwapReclaimed: boolean;
  almaAligned: boolean;
  stochConfirmed: boolean;
  spreadOk: boolean;
  reason: string;
  updatedAtUtc: string;
}

export type BracketLifecycle =
  | 'IDLE'
  | 'ARMED'
  | 'ACTIVE'
  | 'TRAILING'
  | 'TP_HIT'
  | 'SL_HIT'
  | 'CANCELLED';

export interface BracketState {
  tradeId: string | null;
  symbol: string | null;
  venue: MarketVenueId | null;
  side: 'LONG' | 'SHORT' | null;
  lifecycle: BracketLifecycle;
  entryPrice: number | null;
  markPrice: number | null;
  stopPrice: number | null;
  trailingStopPrice: number | null;
  targetPrice: number | null;
  rMultiple: number;
  distanceToStopPct: number | null;
  distanceToTargetPct: number | null;
  lastAction: string;
  updatedAtUtc: string;
}

export interface DeskState {
  engineRunning: boolean;
  executionMode: ExecutionMode;
  liveBrokerConfigured: boolean;
  brokerProvider: string;
  cycleCount: number;
  lastCycleUtc: string | null;
  nextCycleUtc: string | null;
  activeVenue: MarketVenueId;
  activeSymbol: string;
  activeInterval: string;
  activeTarget: HuntingTarget | null;
  active_target?: HuntingTarget | null;
  currentDeskIndex: number;
  current_desk_index?: number;
  huntStatus: HuntStatus;
  huntLeads: HuntLead[];
  vetoReason: string | null;
  pelosiContext?: PelosiContext | null;
  timeMachine?: TimeMachineResult | null;
  entryMonitor?: EntryMonitorState | null;
  bracketState?: BracketState | null;
  cloudDbEnabled?: boolean;
  criticalFailure?: boolean;
  criticalFailureReasons?: string[];
  confluencePct: number;
  pendingProposal: CycleProposal | null;
  agents: AgentInfo[];
  venueActivity: VenueAgentActivity[];
  risk: RiskState;
  tape: TapeEntry[];
  quota: QuotaEntry[];
  positions: PositionRecord[];
  trades: TradeRecord[];
  events: DeskEvent[];
  darwinRegistry: DarwinStrategy[];
  debates: DebateEntry[];
  attribution: TradeAttributionRecord[];
  agentWeights: AgentWeightAdjustment[];
  empiricalMemory: EmpiricalMemorySummary;
}


