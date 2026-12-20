import { desc, eq } from 'drizzle-orm';
import { db } from './index.ts';
import {
  congressionalSignals,
  deskEvents,
  kvState,
  positions,
  simulationRuns,
  trades,
  users,
} from './schema.ts';

export interface SimulationRunInput {
  runId: string;
  symbol: string;
  venue: string;
  iterations: number;
  progressPct: number;
  simConfidence: number;
  winRatePct: number;
  expectedR: number;
  p95DrawdownPct: number;
  status: string;
  createdAtUtc: string;
}

export interface CongressionalSignalInput {
  symbol: string;
  politician: string;
  party: string;
  transactionType: string;
  amountRange: string;
  transactionDate: string;
  disclosureDate: string;
  source: string;
  sentimentBias: string;
  fetchedAtUtc: string;
}

export async function getOrCreateUser(uid: string, email: string) {
  try {
    const result = await db
      .insert(users)
      .values({ uid, email })
      .onConflictDoUpdate({
        target: users.uid,
        set: { email },
      })
      .returning();
    return result[0];
  } catch (error) {
    console.error('Database user upsert failed:', error);
    throw new Error('Database query failed. Please try again later.', { cause: error });
  }
}

export async function syncKvToCloud(key: string, value: unknown): Promise<void> {
  try {
    await db
      .insert(kvState)
      .values({ key, value: value as Record<string, unknown>, updatedAt: new Date() })
      .onConflictDoUpdate({
        target: kvState.key,
        set: { value: value as Record<string, unknown>, updatedAt: new Date() },
      });
  } catch (error) {
    console.error('Cloud KV sync failed:', error);
    throw new Error('Database write failed. Please try again later.', { cause: error });
  }
}

export async function recordCloudEvent(
  eventType: string,
  payload: Record<string, unknown>,
  timestampUtc: string,
): Promise<void> {
  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      await db.insert(deskEvents).values({
        eventType,
        payload,
        timestampUtc,
      });
      return;
    } catch (error) {
      const msg = error instanceof Error ? error.message : String(error);
      const isTransient =
        msg.includes('Connection terminated') ||
        msg.includes('ECONNRESET') ||
        msg.includes('timeout') ||
        msg.includes('57P01');
      if (attempt === 0 && isTransient) {
        await new Promise((r) => setTimeout(r, 400));
        continue;
      }
      console.warn(`[WARN] Cloud SQL event mirror (${eventType}) skipped: ${msg.split('\n')[0]}`);
      return;
    }
  }
}

export async function upsertSimulationRun(run: SimulationRunInput) {
  try {
    const rows = await db
      .insert(simulationRuns)
      .values({
        runId: run.runId,
        symbol: run.symbol,
        venue: run.venue,
        iterations: run.iterations,
        progressPct: run.progressPct,
        simConfidence: run.simConfidence,
        winRatePct: run.winRatePct,
        expectedR: run.expectedR,
        p95DrawdownPct: run.p95DrawdownPct,
        status: run.status,
        createdAtUtc: run.createdAtUtc,
      })
      .onConflictDoUpdate({
        target: simulationRuns.runId,
        set: {
          progressPct: run.progressPct,
          simConfidence: run.simConfidence,
          winRatePct: run.winRatePct,
          expectedR: run.expectedR,
          p95DrawdownPct: run.p95DrawdownPct,
          status: run.status,
        },
      })
      .returning();
    return rows[0];
  } catch (error) {
    console.error('Cloud simulation upsert failed:', error);
    throw new Error('Database write failed. Please try again later.', { cause: error });
  }
}

export async function listRecentSimulationRuns(limit = 20) {
  try {
    return await db
      .select()
      .from(simulationRuns)
      .orderBy(desc(simulationRuns.id))
      .limit(limit);
  } catch (error) {
    console.error('Cloud simulation list failed:', error);
    throw new Error('Database query failed. Please try again later.', { cause: error });
  }
}

export async function saveCongressionalSignals(
  symbol: string,
  signals: CongressionalSignalInput[],
): Promise<void> {
  if (signals.length === 0) return;
  try {
    await db
      .delete(congressionalSignals)
      .where(eq(congressionalSignals.symbol, symbol.toUpperCase()));
    await db.insert(congressionalSignals).values(
      signals.map((s) => ({
        symbol: s.symbol.toUpperCase(),
        politician: s.politician,
        party: s.party,
        transactionType: s.transactionType,
        amountRange: s.amountRange,
        transactionDate: s.transactionDate,
        disclosureDate: s.disclosureDate,
        source: s.source,
        sentimentBias: s.sentimentBias,
        fetchedAtUtc: s.fetchedAtUtc,
      })),
    );
  } catch (error) {
    console.error('Cloud congressional signals save failed:', error);
    throw new Error('Database write failed. Please try again later.', { cause: error });
  }
}

export async function listCloudTradesForUser(ownerUid: string, limit = 50) {
  try {
    return await db
      .select()
      .from(trades)
      .where(eq(trades.ownerUid, ownerUid))
      .orderBy(desc(trades.recordedAtUtc))
      .limit(limit);
  } catch (error) {
    console.error('Cloud trade list failed:', error);
    throw new Error('Database query failed. Please try again later.', { cause: error });
  }
}

export async function listCloudPositions(limit = 25) {
  try {
    return await db
      .select()
      .from(positions)
      .orderBy(desc(positions.openedAtUtc))
      .limit(limit);
  } catch (error) {
    console.error('Cloud positions list failed:', error);
    throw new Error('Database query failed. Please try again later.', { cause: error });
  }
}

export async function listRecentCloudEvents(limit = 50) {
  try {
    return await db
      .select()
      .from(deskEvents)
      .orderBy(desc(deskEvents.id))
      .limit(limit);
  } catch (error) {
    console.error('Cloud event list failed:', error);
    throw new Error('Database query failed. Please try again later.', { cause: error });
  }
}
