import { useState } from 'react';
import { Activity, Download, Play, Radar } from 'lucide-react';
import { apiFetch } from '../lib/api.ts';
import type { ExecutionMode } from '../types/desk.ts';
import logoUrl from '../assets/logo.svg';

interface HeaderBarProps {
  connected: boolean;
  probing: boolean;
  cycling: boolean;
  executionMode: ExecutionMode;
  onRunProbe: () => void;
  onRunCycle: () => void;
}

export function HeaderBar({
  connected,
  probing,
  cycling,
  executionMode,
  onRunProbe,
  onRunCycle,
}: HeaderBarProps) {
  const [downloading, setDownloading] = useState(false);

  const handleDownloadZip = async () => {
    setDownloading(true);
    try {
      const res = await apiFetch('/api/download-zip', { cache: 'no-store' });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const contentType = res.headers.get('content-type') ?? '';
      if (!contentType.includes('zip') && !contentType.includes('octet-stream')) {
        throw new Error(`Unexpected response type: ${contentType}`);
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'QuantDesk-Source-And-Installer.zip';
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
    } catch (err) {
      console.error('ZIP download failed:', err);
    } finally {
      setDownloading(false);
    }
  };

  return (
    <header className="flex flex-wrap items-center justify-between gap-4 border-b border-[#334155] bg-[#0F1624] px-5 py-3">
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-2.5 whitespace-nowrap shrink-0">
          <img
            src={logoUrl}
            alt="QuantDesk logo"
            className="h-7 w-7 shrink-0"
          />
          <span className="font-display text-lg font-bold tracking-tight text-[#f1f5f9]">
            QuantDesk
          </span>
        </div>

        <span className="text-[#334155]" aria-hidden="true">
          |
        </span>

        <div
          className="flex items-center gap-2 text-xs font-medium whitespace-nowrap shrink-0"
          aria-live="polite"
        >
          <span
            className={`h-2 w-2 rounded-full ${
              connected ? 'bg-[#34d399] animate-pulse' : 'bg-[#fb7185]'
            }`}
          />
          <span className={connected ? 'text-[#34d399]' : 'text-[#fb7185]'}>
            {connected ? 'Live' : 'Disconnected'}
          </span>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2.5 shrink-0">
        <button
          type="button"
          onClick={onRunProbe}
          disabled={probing}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#334155] bg-[#090D16] px-3 py-1.5 text-xs font-medium text-[#f1f5f9] transition-colors hover:border-[#38bdf8]/60 hover:text-[#38bdf8] disabled:opacity-50 whitespace-nowrap shrink-0 cursor-pointer"
        >
          <Radar className="h-3.5 w-3.5" />
          {probing ? 'Probing Venues...' : 'Coverage Probe'}
        </button>

        <button
          type="button"
          onClick={onRunCycle}
          disabled={cycling}
          className="inline-flex items-center gap-1.5 rounded-md bg-[#38bdf8] px-3.5 py-1.5 text-xs font-semibold text-[#090D16] transition-colors hover:bg-[#38bdf8]/90 disabled:opacity-60 whitespace-nowrap shrink-0 cursor-pointer"
        >
          {cycling ? (
            <Activity className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Play className="h-3.5 w-3.5" />
          )}
          {cycling
            ? 'Running Cycle...'
            : executionMode === 'LIVE'
              ? 'Run Live Cycle'
              : 'Run Paper Cycle'}
        </button>

        <button
          type="button"
          onClick={() => void handleDownloadZip()}
          disabled={downloading}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#334155] bg-[#090D16] px-3 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:border-slate-500 hover:text-[#f1f5f9] disabled:opacity-50 whitespace-nowrap shrink-0 cursor-pointer"
        >
          <Download className="h-3.5 w-3.5" />
          {downloading ? 'Preparing ZIP...' : 'Download ZIP'}
        </button>
      </div>
    </header>
  );
}
