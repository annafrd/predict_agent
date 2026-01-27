import { useState, useEffect, useCallback, useRef } from 'react';
import type { AgentStatus, CycleLog, Session } from './types';
import * as api from './api';
import './App.css';

interface TextLog {
  id: number;
  timestamp: string;
  level: string;
  message: string;
}

type WebSocketMessage =
  | { type: 'init'; logs: CycleLog[] }
  | { type: 'init_text_logs'; logs: TextLog[] }
  | { type: 'log'; log: CycleLog }
  | { type: 'status'; status: AgentStatus }
  | { type: 'text_log'; log: TextLog };

function useWebSocket(
  onMessage: (msg: WebSocketMessage) => void,
  onConnectionChange: (connected: boolean) => void
) {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<number | null>(null);

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const ws = new WebSocket(`${protocol}//${window.location.host}/ws/logs`);

    ws.onopen = () => {
      onConnectionChange(true);
      // Start ping interval to keep connection alive
      const pingInterval = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send('ping');
        }
      }, 30000);
      ws.addEventListener('close', () => clearInterval(pingInterval));
    };

    ws.onmessage = (event) => {
      if (event.data === 'pong') return;
      try {
        const msg = JSON.parse(event.data) as WebSocketMessage;
        onMessage(msg);
      } catch (e) {
        console.error('Failed to parse WebSocket message:', e);
      }
    };

    ws.onclose = () => {
      onConnectionChange(false);
      wsRef.current = null;
      // Reconnect after 2 seconds
      reconnectTimeoutRef.current = window.setTimeout(connect, 2000);
    };

    ws.onerror = (err) => {
      console.error('WebSocket error:', err);
      ws.close();
    };

    wsRef.current = ws;
  }, [onMessage, onConnectionChange]);

  useEffect(() => {
    connect();
    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      wsRef.current?.close();
    };
  }, [connect]);

  return wsRef;
}

function App() {
  const [status, setStatus] = useState<AgentStatus | null>(null);
  const [logs, setLogs] = useState<CycleLog[]>([]);
  const [selectedLog, setSelectedLog] = useState<CycleLog | null>(null);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [loading, setLoading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [intervalSec, setIntervalSec] = useState(60);
  const [cycles, setCycles] = useState(0);
  const [wsConnected, setWsConnected] = useState(false);
  const [textLogs, setTextLogs] = useState<TextLog[]>([]);
  const selectedLogRef = useRef<CycleLog | null>(null);
  const logsEndRef = useRef<HTMLDivElement | null>(null);

  // Keep ref in sync with state for WebSocket callback
  useEffect(() => {
    selectedLogRef.current = selectedLog;
  }, [selectedLog]);

  const handleWebSocketMessage = useCallback((msg: WebSocketMessage) => {
    if (msg.type === 'init') {
      setLogs(msg.logs);
      if (msg.logs.length > 0 && !selectedLogRef.current) {
        setSelectedLog(msg.logs[msg.logs.length - 1]);
      }
    } else if (msg.type === 'init_text_logs') {
      setTextLogs(msg.logs);
    } else if (msg.type === 'log') {
      setLogs((prev) => {
        // Check if log already exists (by cycle_id)
        const exists = prev.some((l) => l.cycle_id === msg.log.cycle_id);
        if (exists) return prev;
        const newLogs = [...prev, msg.log];
        return newLogs;
      });
      // Auto-select the latest log
      setSelectedLog(msg.log);
    } else if (msg.type === 'text_log') {
      setTextLogs((prev) => {
        // Deduplicate by ID
        if (prev.some((l) => l.id === msg.log.id)) return prev;
        return [...prev, msg.log];
      });
    } else if (msg.type === 'status') {
      setStatus(msg.status);
    }
  }, []);

  useWebSocket(handleWebSocketMessage, setWsConnected);

  const fetchStatus = useCallback(async () => {
    try {
      const s = await api.getStatus();
      setStatus(s);
    } catch (e) {
      console.error('Status fetch failed:', e);
    }
  }, []);

  const fetchSessions = useCallback(async () => {
    try {
      const data = await api.getSessions();
      setSessions(data.sessions);
    } catch (e) {
      console.error('Sessions fetch failed:', e);
    }
  }, []);

  const fetchLogs = useCallback(async () => {
    try {
      const data = await api.getLogs();
      setLogs(data.logs);
    } catch (e) {
      console.error('Logs fetch failed:', e);
    }
  }, []);

  // Initial fetch for status and sessions
  useEffect(() => {
    fetchStatus();
    fetchSessions();
    // Periodic status fetch as fallback (less frequent since we have WebSocket)
    const statusInterval = window.setInterval(fetchStatus, 10000);
    return () => clearInterval(statusInterval);
  }, [fetchStatus, fetchSessions]);

  // Auto-scroll logs to bottom
  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [textLogs]);

  const handleInitialize = async () => {
    setError(null);
    try {
      await api.initialize(false);
      // Initialization runs in background, status will update via WebSocket
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to initialize');
    }
  };

  const handleRunCycle = async () => {
    setLoading('cycle');
    setError(null);
    try {
      const log = await api.runCycle();
      setSelectedLog(log);
      await fetchLogs();
      await fetchStatus();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Cycle failed');
    }
    setLoading(null);
  };

  const handleStartLoop = async () => {
    setLoading('start');
    setError(null);
    try {
      await api.startLoop(cycles, intervalSec);
      await fetchStatus();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to start loop');
    }
    setLoading(null);
  };

  const handleStopLoop = async () => {
    setLoading('stop');
    setError(null);
    try {
      await api.stopLoop();
      await fetchStatus();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to stop loop');
    }
    setLoading(null);
  };

  const handleReset = async () => {
    if (!confirm('Reset the agent? This will clear current session data.')) return;
    setLoading('reset');
    setError(null);
    try {
      await api.resetAgent();
      setLogs([]);
      setSelectedLog(null);
      setTextLogs([]);
      await fetchStatus();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to reset');
    }
    setLoading(null);
  };

  const handleLoadSession = async (filename: string) => {
    if (!filename) return;
    setLoading('session');
    setError(null);
    try {
      const data = await api.loadSession(filename);
      setLogs(data.logs);
      if (data.logs.length > 0) {
        setSelectedLog(data.logs[data.logs.length - 1]);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load session');
    }
    setLoading(null);
  };

  return (
    <div className="app">
      <header className="header">
        <h1>Solana Price Prediction Agent</h1>
        <div className={`connection-status ${wsConnected ? 'connected' : 'disconnected'}`}>
          <span className="status-dot"></span>
          {wsConnected ? 'Live' : 'Reconnecting...'}
        </div>
      </header>

      <div className="layout">
        <aside className="sidebar">
          <section className="panel">
            <h2>Controls</h2>
            <div className="controls">
              <button
                className="btn btn-primary"
                onClick={handleInitialize}
                disabled={status?.initializing || status?.initialized}
              >
                {status?.initializing ? 'Initializing...' : 'Initialize Agent'}
              </button>

              <button
                className="btn btn-success"
                onClick={handleRunCycle}
                disabled={loading === 'cycle' || !status?.initialized || status?.running}
              >
                {loading === 'cycle' ? 'Running...' : 'Run Single Cycle'}
              </button>

              <div className="input-group">
                <label>Interval (seconds)</label>
                <input
                  type="number"
                  value={intervalSec}
                  onChange={(e) => setIntervalSec(Number(e.target.value))}
                  min={10}
                  max={300}
                />
              </div>

              <div className="input-group">
                <label>Cycles (0 = indefinite)</label>
                <input
                  type="number"
                  value={cycles}
                  onChange={(e) => setCycles(Number(e.target.value))}
                  min={0}
                />
              </div>

              <button
                className="btn btn-success"
                onClick={handleStartLoop}
                disabled={loading === 'start' || !status?.initialized || status?.running}
              >
                {loading === 'start' ? 'Starting...' : 'Start Loop'}
              </button>

              <button
                className="btn btn-danger"
                onClick={handleStopLoop}
                disabled={loading === 'stop' || !status?.running}
              >
                {loading === 'stop' ? 'Stopping...' : 'Stop Loop'}
              </button>

              <button
                className="btn btn-secondary"
                onClick={handleReset}
                disabled={loading === 'reset'}
              >
                Reset Agent
              </button>
            </div>

            {(error || status?.init_error) && (
              <div className="error">{error || status?.init_error}</div>
            )}
          </section>

          <section className="panel">
            <h2>Status</h2>
            <div className="status-grid">
              <StatusItem
                label="State"
                value={
                  status?.initializing
                    ? 'Initializing...'
                    : status?.init_error
                    ? 'Error'
                    : !status?.initialized
                    ? 'Not Ready'
                    : status.running
                    ? 'Running'
                    : 'Ready'
                }
                className={
                  status?.initializing
                    ? 'initializing'
                    : status?.init_error
                    ? 'stopped'
                    : !status?.initialized
                    ? 'stopped'
                    : status.running
                    ? 'running'
                    : ''
                }
              />
              <StatusItem label="Cycles" value={status?.total_cycles ?? 0} />
              <StatusItem label="Buffer" value={status?.buffer_size ?? 0} />
              <StatusItem
                label="Price"
                value={status?.latest_price ? `$${status.latest_price.toFixed(2)}` : '-'}
              />
              <StatusItem
                label="Volatility"
                value={
                  status?.volatility_1h
                    ? `${(status.volatility_1h * 100).toFixed(2)}%`
                    : '-'
                }
              />
              <StatusItem label="Grok" value={status?.grok_available ? 'Yes' : 'No'} />
            </div>
          </section>

          <section className="panel">
            <h2>Historical Sessions</h2>
            <select
              onChange={(e) => handleLoadSession(e.target.value)}
              disabled={loading === 'session'}
            >
              <option value="">-- Select Session --</option>
              {sessions.map((s) => (
                <option key={s.filename} value={s.filename}>
                  {s.filename}
                </option>
              ))}
            </select>
            <button
              className="btn btn-secondary"
              onClick={fetchSessions}
              style={{ marginTop: '8px', width: '100%' }}
            >
              Refresh Sessions
            </button>
          </section>
        </aside>

        <main className="main-content">
          <section className="panel">
            <h2>Latest Cycle Result</h2>
            {selectedLog ? (
              <CycleResult log={selectedLog} />
            ) : (
              <div className="empty-state">
                No cycle results yet. Initialize the agent and run a cycle.
              </div>
            )}
          </section>

          <section className="panel">
            <h2>Cycle History</h2>
            {logs.length > 0 ? (
              <CycleHistory logs={logs} onSelect={setSelectedLog} selected={selectedLog} />
            ) : (
              <div className="empty-state">No cycles recorded yet.</div>
            )}
          </section>

          <section className="panel logs-panel">
            <h2>Logs</h2>
            <div className="logs-container">
              {textLogs.length > 0 ? (
                textLogs.map((log) => (
                  <div key={log.id} className={`log-entry log-${log.level}`}>
                    <span className="log-time">
                      {new Date(log.timestamp).toLocaleTimeString()}
                    </span>
                    <span className="log-message">{log.message}</span>
                  </div>
                ))
              ) : (
                <div className="empty-state">
                  No logs yet. Initialize the agent to see logs.
                </div>
              )}
              <div ref={logsEndRef} />
            </div>
          </section>
        </main>
      </div>
    </div>
  );
}

function StatusItem({
  label,
  value,
  className = '',
}: {
  label: string;
  value: string | number;
  className?: string;
}) {
  return (
    <div className="status-item">
      <div className="status-label">{label}</div>
      <div className={`status-value ${className}`}>{value}</div>
    </div>
  );
}

function Badge({ value, type }: { value: string; type?: 'action' | 'guardrail' }) {
  let className = 'badge';
  if (type === 'action') {
    if (value === 'BUY') className += ' badge-buy';
    else if (value === 'SELL') className += ' badge-sell';
    else className += ' badge-hold';
  } else {
    const upper = value?.toUpperCase();
    if (upper === 'PASS') className += ' badge-pass';
    else if (upper === 'WARN') className += ' badge-warn';
    else if (upper === 'BLOCK') className += ' badge-block';
    else className += ' badge-hold';
  }
  return <span className={className}>{value}</span>;
}

function CycleResult({ log }: { log: CycleLog }) {
  const action = log.reasoning?.recommendation || log.simulation?.action || 'N/A';
  const guardrailResult = log.guardrails?.final_result || 'N/A';

  return (
    <div className="cycle-result">
      <div className="cycle-header">
        <span className="cycle-meta">
          Cycle #{log.cycle_id} - {log.timestamp}
        </span>
        <Badge value={action} type="action" />
      </div>

      <div className="section">
        <div className="section-title">Data</div>
        <DataRow label="Current Price" value={`$${(log.data?.current_price || 0).toFixed(2)}`} />
        <DataRow label="Buffer Size" value={`${log.data?.buffer_size || 0} points`} />
        <DataRow label="Source" value={log.data?.source || 'N/A'} />
      </div>

      <div className="section">
        <div className="section-title">Prediction</div>
        {log.prediction?.predicted_price ? (
          <>
            <DataRow
              label="Predicted Price"
              value={`$${log.prediction.predicted_price.toFixed(2)}`}
            />
            <DataRow
              label="Change"
              value={`${log.prediction.predicted_change_pct! > 0 ? '+' : ''}${log.prediction.predicted_change_pct!.toFixed(2)}%`}
              valueClass={
                log.prediction.predicted_change_pct! > 0
                  ? 'positive'
                  : log.prediction.predicted_change_pct! < 0
                  ? 'negative'
                  : ''
              }
            />
            <DataRow
              label="Confidence Interval"
              value={`$${log.prediction.confidence_interval![0].toFixed(2)} - $${log.prediction.confidence_interval![1].toFixed(2)}`}
            />
            <DataRow
              label="Confidence Score"
              value={`${(log.prediction.confidence_score! * 100).toFixed(0)}%`}
            />
          </>
        ) : (
          <DataRow label="Status" value={log.prediction?.status || 'N/A'} />
        )}
      </div>

      <div className="section">
        <div className="section-title">Reasoning</div>
        <DataRow
          label="Recommendation"
          value={<Badge value={action} type="action" />}
        />
        <DataRow label="Confidence" value={log.reasoning?.confidence || 'N/A'} />
        <DataRow
          label="Position Size"
          value={`${log.reasoning?.suggested_position_size || 0}%`}
        />
        {log.reasoning?.explanation && (
          <div className="explanation">{log.reasoning.explanation}</div>
        )}
      </div>

      <div className="section">
        <div className="section-title">Guardrails</div>
        <DataRow
          label="Volatility Check"
          value={<Badge value={log.guardrails?.volatility_check || 'N/A'} />}
        />
        <DataRow
          label="RPC Check"
          value={<Badge value={log.guardrails?.rpc_volatility_check || 'N/A'} />}
        />
        <DataRow
          label="Confidence Check"
          value={<Badge value={log.guardrails?.confidence_check || 'N/A'} />}
        />
        <DataRow
          label="Final Result"
          value={<Badge value={guardrailResult} />}
        />
      </div>

      <div className="section">
        <div className="section-title">Simulation</div>
        <DataRow label="Action" value={log.simulation?.action || 'N/A'} />
        {log.simulation?.amount_usd && (
          <DataRow label="Amount" value={`$${log.simulation.amount_usd.toFixed(2)}`} />
        )}
        {log.simulation?.reason && (
          <DataRow label="Reason" value={log.simulation.reason} />
        )}
      </div>

      <div className="cycle-footer">
        Duration: {log.duration_ms ? `${log.duration_ms.toFixed(0)}ms` : 'N/A'}
        {log.errors && log.errors.length > 0 && (
          <span className="errors"> | Errors: {log.errors.join(', ')}</span>
        )}
      </div>
    </div>
  );
}

function DataRow({
  label,
  value,
  valueClass = '',
}: {
  label: string;
  value: React.ReactNode;
  valueClass?: string;
}) {
  return (
    <div className="data-row">
      <span className="data-label">{label}</span>
      <span className={`data-value ${valueClass}`}>{value}</span>
    </div>
  );
}

function CycleHistory({
  logs,
  onSelect,
  selected,
}: {
  logs: CycleLog[];
  onSelect: (log: CycleLog) => void;
  selected: CycleLog | null;
}) {
  return (
    <table className="log-table">
      <thead>
        <tr>
          <th>Cycle</th>
          <th>Time</th>
          <th>Price</th>
          <th>Pred. Change</th>
          <th>Action</th>
          <th>Guardrails</th>
          <th>Duration</th>
        </tr>
      </thead>
      <tbody>
        {[...logs].reverse().map((log) => {
          const action = log.reasoning?.recommendation || log.simulation?.action || 'N/A';
          const guardrailResult = log.guardrails?.final_result || 'N/A';
          const isSelected = selected?.cycle_id === log.cycle_id;

          return (
            <tr
              key={log.cycle_id}
              onClick={() => onSelect(log)}
              className={isSelected ? 'selected' : ''}
            >
              <td>#{log.cycle_id}</td>
              <td>{new Date(log.timestamp).toLocaleTimeString()}</td>
              <td>${(log.data?.current_price || 0).toFixed(2)}</td>
              <td>
                {log.prediction?.predicted_change_pct != null
                  ? `${log.prediction.predicted_change_pct > 0 ? '+' : ''}${log.prediction.predicted_change_pct.toFixed(2)}%`
                  : '-'}
              </td>
              <td>
                <Badge value={action} type="action" />
              </td>
              <td>
                <Badge value={guardrailResult} />
              </td>
              <td>{log.duration_ms ? `${log.duration_ms.toFixed(0)}ms` : '-'}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

export default App;
