import { useEffect, useState, type ReactNode } from 'react';
import { onAuthStateChanged, type User } from 'firebase/auth';
import type { ExecutionMode } from '../types/desk.ts';
import { auth, logOut, signInWithGoogle } from '../lib/firebase.ts';
import { apiFetch } from '../lib/api.ts';
import { HeaderBar } from './HeaderBar.tsx';

export type DeskTab =
  | 'dashboard'
  | 'screener'
  | 'agents'
  | 'tape'
  | 'darwin'
  | 'trace'
  | 'analyst';

const TABS: Array<{ id: DeskTab; label: string }> = [
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'screener', label: 'Technical Screener' },
  { id: 'agents', label: 'Agent Desk' },
  { id: 'tape', label: 'Market Tape' },
  { id: 'darwin', label: 'Darwin Protocol' },
  { id: 'trace', label: 'Trade Trace' },
  { id: 'analyst', label: 'AI Analyst' },
];

interface DashboardShellProps {
  activeTab: DeskTab;
  onSelectTab: (tab: DeskTab) => void;
  connected: boolean;
  probing: boolean;
  cycling: boolean;
  executionMode: ExecutionMode;
  liveBrokerConfigured: boolean;
  brokerProvider: string;
  criticalFailure?: boolean;
  criticalFailureReasons?: string[];
  onToggleExecutionMode: (mode: ExecutionMode) => void;
  onRunProbe: () => void;
  onRunCycle: () => void;
  cycleCount: number;
  lastCycleUtc: string | null;
  children: ReactNode;
}

export function DashboardShell({
  activeTab,
  onSelectTab,
  connected,
  probing,
  cycling,
  executionMode,
  liveBrokerConfigured,
  brokerProvider,
  criticalFailure,
  criticalFailureReasons = [],
  onToggleExecutionMode,
  onRunProbe,
  onRunCycle,
  cycleCount,
  lastCycleUtc,
  children,
}: DashboardShellProps) {
  const [user, setUser] = useState<User | null>(null);
  const [authBusy, setAuthBusy] = useState(false);

  useEffect(() => {
    if (!auth) return;
    const unsub = onAuthStateChanged(auth, (u) => {
      setUser(u);
      if (u) {
        void apiFetch('/api/auth/me', {}, { requireAuth: true }).catch(() => {});
      }
    });
    return () => unsub();
  }, []);

  const handleAuthClick = async () => {
    setAuthBusy(true);
    try {
      if (user) {
        await logOut();
      } else {
        await signInWithGoogle();
      }
    } catch {
      // User cancelled popup
    } finally {
      setAuthBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#090D16] text-[#f1f5f9] flex flex-col">
      <HeaderBar
        connected={connected}
        probing={probing}
        cycling={cycling}
        executionMode={executionMode}
        onRunProbe={onRunProbe}
        onRunCycle={onRunCycle}
      />

      <nav
        aria-label="Workspace sections"
        className="flex flex-wrap items-center justify-between gap-4 border-b border-[#334155] bg-[#090D16] px-5"
      >
        <div className="flex items-center gap-1 overflow-x-auto">
          {TABS.map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => onSelectTab(tab.id)}
                className={`relative px-3.5 py-2.5 text-xs font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  isActive
                    ? 'text-[#38bdf8]'
                    : 'text-slate-400 hover:text-[#f1f5f9]'
                }`}
              >
                {tab.label}
                {isActive && (
                  <span className="absolute inset-x-2 bottom-0 h-0.5 bg-[#38bdf8]" />
                )}
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-3 text-xs text-slate-400 font-mono tabular-nums whitespace-nowrap shrink-0 py-1.5">
          <div
            className="flex items-center gap-0.5 rounded border border-[#334155] bg-[#0F1624] p-0.5"
            role="group"
            aria-label="Execution mode"
          >
            <button
              type="button"
              onClick={() => onToggleExecutionMode('PAPER')}
              className={`px-2 py-0.5 text-[11px] font-mono rounded-sm transition-colors cursor-pointer ${
                executionMode === 'PAPER'
                  ? 'bg-[#38bdf8] text-[#090D16] font-semibold'
                  : 'text-slate-400 hover:text-[#f1f5f9]'
              }`}
            >
              PAPER
            </button>
            <button
              type="button"
              onClick={() => onToggleExecutionMode('LIVE')}
              className={`px-2 py-0.5 text-[11px] font-mono rounded-sm transition-colors cursor-pointer ${
                executionMode === 'LIVE'
                  ? 'bg-[#fb7185] text-[#090D16] font-semibold'
                  : 'text-slate-400 hover:text-[#f1f5f9]'
              }`}
            >
              LIVE
            </button>
          </div>
          <span
            className={
              executionMode === 'LIVE' && !liveBrokerConfigured
                ? 'text-amber-400'
                : criticalFailure
                  ? 'text-[#fb7185]'
                  : 'text-slate-400'
            }
          >
            {brokerProvider}
          </span>
          <span aria-hidden="true">·</span>
          <span>Cycle #{cycleCount}</span>
          {lastCycleUtc && (
            <>
              <span aria-hidden="true">·</span>
              <span className="hidden lg:inline">
                Last run {new Date(lastCycleUtc).toLocaleTimeString()}
              </span>
            </>
          )}
          <button
            type="button"
            disabled={authBusy}
            onClick={() => void handleAuthClick()}
            className="ml-1 rounded border border-[#334155] bg-[#0F1624] px-2.5 py-1 text-[11px] font-mono text-slate-200 hover:border-[#38bdf8] hover:text-[#38bdf8] disabled:opacity-50 cursor-pointer transition-colors"
            title={user?.email ?? 'Sign in with Google'}
          >
            {user
              ? `${user.email?.split('@')[0] ?? 'Account'} · Sign Out`
              : 'Sign In'}
          </button>
        </div>
      </nav>

      {criticalFailure && criticalFailureReasons.length > 0 && (
        <div
          role="alert"
          className="border-b border-[#fb7185]/60 bg-[#fb7185]/10 px-5 py-3 text-xs text-[#fecdd3]"
        >
          <div className="font-mono font-semibold text-[#fb7185]">
            CRITICAL_FAILURE — DESK HALTED (Fail-Fast Production Mode)
          </div>
          <ul className="mt-1.5 list-disc pl-5 space-y-0.5 font-mono text-[11px]">
            {criticalFailureReasons.map((reason, idx) => (
              <li key={idx}>{reason}</li>
            ))}
          </ul>
        </div>
      )}

      <main className="flex-1 p-4 max-w-[1680px] w-full mx-auto">
        {children}
      </main>
    </div>
  );
}

