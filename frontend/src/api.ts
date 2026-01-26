import type { AgentStatus, CycleLog, Session } from './types';

const API_BASE = '/api';

async function api<T>(endpoint: string, method = 'GET', body?: unknown): Promise<T> {
  const options: RequestInit = {
    method,
    headers: { 'Content-Type': 'application/json' },
  };
  if (body) {
    options.body = JSON.stringify(body);
  }

  const res = await fetch(`${API_BASE}${endpoint}`, options);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(err.detail || 'API Error');
  }
  return res.json();
}

export async function initialize(skipHistorical = false) {
  return api<{ status: string; message: string }>('/initialize', 'POST', {
    skip_historical: skipHistorical,
  });
}

export async function runCycle() {
  return api<CycleLog>('/cycle', 'POST');
}

export async function startLoop(cycles = 0, interval = 60) {
  return api<{ status: string; cycles: number | string; interval: number }>(
    '/start',
    'POST',
    { cycles, interval }
  );
}

export async function stopLoop() {
  return api<{ status: string; message: string }>('/stop', 'POST');
}

export async function getStatus() {
  return api<AgentStatus>('/status');
}

export async function getLogs() {
  return api<{ logs: CycleLog[] }>('/logs');
}

export async function getLatestLog() {
  return api<{ log: CycleLog | null }>('/logs/latest');
}

export async function getSessions() {
  return api<{ sessions: Session[] }>('/logs/sessions');
}

export async function loadSession(filename: string) {
  return api<{ filename: string; logs: CycleLog[] }>(
    `/logs/session/${encodeURIComponent(filename)}`
  );
}

export async function resetAgent() {
  return api<{ status: string; message: string }>('/reset', 'POST');
}
