import { getOptionalBearerToken } from './firebase.ts';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim().replace(/\/+$/, '') ?? '';
const WS_BASE = (import.meta.env.VITE_WS_BASE_URL as string | undefined)?.trim().replace(/\/+$/, '') ?? '';

export function isWebSocketEnabled(): boolean {
  if (WS_BASE) return true;
  if (typeof window === 'undefined') return false;
  // Vercel serverless hosting does not support WebSocket upgrades on *.vercel.app.
  return !window.location.hostname.endsWith('.vercel.app');
}

export function buildApiUrl(path: string): string {
  const clean = path.startsWith('/') ? path : `/${path}`;
  return API_BASE ? `${API_BASE}${clean}` : clean;
}

export function buildWsUrl(path: string): string {
  const clean = path.startsWith('/') ? path : `/${path}`;
  if (WS_BASE) {
    return `${WS_BASE}${clean}`;
  }
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${protocol}//${window.location.host}${clean}`;
}

export async function apiFetch(
  path: string,
  init: RequestInit = {},
  options: { requireAuth?: boolean } = {},
): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = await getOptionalBearerToken();
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  } else if (options.requireAuth) {
    throw new Error('Sign in with Google to access your cloud account.');
  }
  if (typeof init.body === 'string' && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  return fetch(buildApiUrl(path), { ...init, headers });
}
