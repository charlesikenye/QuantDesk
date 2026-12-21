import { useCallback, useEffect, useRef, useState } from 'react';
import type {
  AgentId,
  AgentNodeState,
  BracketState,
  DeskEvent,
  DeskState,
  EntryMonitorState,
  MarketVenueId,
  OrderBookSnapshot,
  TimeMachineResult,
} from '../types/desk.ts';
import { buildApiUrl, buildWsUrl, isWebSocketEnabled } from '../lib/api.ts';

interface DeskWsMessage {
  type: string;
  timestamp_utc?: string;
  data: unknown;
}

export function useDeskWebSocket() {
  const [state, setState] = useState<DeskState | null>(null);
  const [connected, setConnected] = useState(false);
  const [l2Book, setL2Book] = useState<OrderBookSnapshot | null>(null);
  const [l2Connected, setL2Connected] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const deskWsRef = useRef<WebSocket | null>(null);
  const l2WsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const fetchInitialState = useCallback(async () => {
    try {
      const res = await fetch(buildApiUrl('/api/state'));
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = (await res.json()) as DeskState;
      setState(data);
      setError(null);
      if (!isWebSocketEnabled()) {
        setConnected(true);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load desk state');
      if (!isWebSocketEnabled()) {
        setConnected(false);
      }
    }
  }, []);

  useEffect(() => {
    void fetchInitialState();

    let unmounted = false;
    if (!isWebSocketEnabled()) {
      const pollTimer = setInterval(() => {
        if (!unmounted) void fetchInitialState();
      }, 10000);
      return () => {
        unmounted = true;
        clearInterval(pollTimer);
      };
    }

    let retryMs = 2500;
    const connect = () => {
      if (unmounted) return;
      const ws = new WebSocket(buildWsUrl('/ws'));
      deskWsRef.current = ws;

      ws.onopen = () => {
        if (!unmounted) {
          retryMs = 2500;
          setConnected(true);
          setError(null);
        }
      };

      ws.onclose = () => {
        if (!unmounted) {
          setConnected(false);
          const delay = retryMs;
          retryMs = Math.min(30000, retryMs * 2);
          reconnectTimerRef.current = setTimeout(connect, delay);
        }
      };

      ws.onerror = () => {
        if (!unmounted) setConnected(false);
      };

      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data as string) as DeskWsMessage;
          if (msg.type === 'DESK_STATE') {
            setState(msg.data as DeskState);
            return;
          }
          if (msg.type === 'SIMULATION_PROGRESS') {
            const sim = msg.data as TimeMachineResult;
            setState((prev) => (prev ? { ...prev, timeMachine: sim } : prev));
            return;
          }
          if (msg.type === 'ENTRY_READY') {
            const entry = msg.data as EntryMonitorState;
            setState((prev) => (prev ? { ...prev, entryMonitor: entry } : prev));
            return;
          }
          if (msg.type === 'BRACKET_STATUS') {
            const bracket = msg.data as BracketState;
            setState((prev) => (prev ? { ...prev, bracketState: bracket } : prev));
            return;
          }
          if (msg.type === 'AGENT_STATE') {
            const payload = msg.data as {
              agentId: AgentId;
              state: AgentNodeState;
              confidence: number;
              summary: string;
              verdict: string;
              confluencePct: number;
            };
            setState((prev) => {
              if (!prev) return prev;
              return {
                ...prev,
                confluencePct: payload.confluencePct,
                agents: prev.agents.map((a) =>
                  a.id === payload.agentId
                    ? {
                        ...a,
                        state: payload.state,
                        confidence: payload.confidence,
                        summary: payload.summary,
                        verdict: payload.verdict,
                        lastUpdatedUtc: msg.timestamp_utc ?? a.lastUpdatedUtc,
                      }
                    : a,
                ),
              };
            });
            return;
          }

          // Structured event log stream
          const ev = msg.data as DeskEvent;
          if (ev && typeof ev.id === 'number' && ev.event_type) {
            setState((prev) => {
              if (!prev) return prev;
              if (prev.events.some((existing) => existing.id === ev.id)) {
                return prev;
              }
              return {
                ...prev,
                events: [ev, ...prev.events].slice(0, 120),
              };
            });
          }
        } catch {
          // Ignore malformed frame
        }
      };
    };

    connect();

    return () => {
      unmounted = true;
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      deskWsRef.current?.close();
    };
  }, [fetchInitialState]);

  const activeVenue: MarketVenueId =
    state?.activeSymbol ? state.activeVenue : (state?.activeTarget?.venue ?? state?.activeVenue ?? 'crypto_spot');
  const activeSymbol: string =
    state?.activeSymbol || state?.activeTarget?.symbol || '';

  useEffect(() => {
    if (!activeSymbol || !isWebSocketEnabled()) {
      setL2Book(null);
      setL2Connected(false);
      return;
    }
    let unmounted = false;
    const wsUrl = buildWsUrl(
      `/ws/l2/${encodeURIComponent(activeVenue)}/${encodeURIComponent(activeSymbol)}`,
    );

    const ws = new WebSocket(wsUrl);
    l2WsRef.current = ws;

    ws.onopen = () => {
      if (!unmounted) setL2Connected(true);
    };
    ws.onclose = () => {
      if (!unmounted) setL2Connected(false);
    };
    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data as string) as {
          type: string;
          data: OrderBookSnapshot;
        };
        if (msg.type === 'L2_SNAPSHOT' && msg.data) {
          setL2Book(msg.data);
        }
      } catch {
        // Ignore
      }
    };

    return () => {
      unmounted = true;
      ws.close();
    };
  }, [activeVenue, activeSymbol]);

  return {
    state,
    setState,
    connected,
    l2Book,
    l2Connected,
    error,
    refreshState: fetchInitialState,
  };
}
