import { useState, useEffect, useCallback } from 'react';
import type { AgentStatus, CycleLog, Session } from './types';
import * as api from './api';
import './App.css';

function App() {
  const [status, setStatus] = useState<AgentStatus | null>(null);
  const [logs, setLogs] = useState<CycleLog[]>([]);
  const [selectedLog, setSelectedLog] = useState<CycleLog | null>(null);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [loading, setLoading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [intervalSec, setIntervalSec] = useState(60);
  const [cycles, setCycles] = useState(0);

  const fetchStatus = useCallback(async () => {
    try {
      const s = await api.getStatus();
      setStatus(s);
    } catch (e) {
      console.error('Status fetch failed:', e);
    }
  }, []);

  const fetchLogs = useCallback(async () => {
    try {
      const data = await api.getLogs();
      setLogs(data.logs);
      if (data.logs.length > 0 && !selectedLog) {
        setSelectedLog(data.logs[data.logs.length - 1]);
      }
    } catch (e) {
      console.error('Logs fetch failed:', e);
    }
  }, [selectedLog]);

  const fetchSessions = useCallback(async () => {
    try {
      const data = await api.getSessions();
      setSessions(data.sessions);
    } catch (e) {
      console.error('Sessions fetch failed:', e);
    }
  }, []);

  useEffect(() => {
    fetchStatus();
    fetchSessions();
    const statusInterval = window.setInterval(fetchStatus, 5000);
    return () => clearInterval(statusInterval);
  }, [fetchStatus, fetchSessions]);

  useEffect(() => {
    if (status?.running) {
      const logsInterval = window.setInterval(() => {
        fetchLogs();
        fetchStatus();
      }, 3000);
      return () => clearInterval(logsInterval);
    }
  }, [status?.running, fetchLogs, fetchStatus]);

  const handleInitialize = async () => {
    setLoading('init');
    setError(null);
    try {
      await api.initialize(false);
      await fetchStatus();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to initialize');
    }
    setLoading(null);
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
      </header>

      <div className="layout">
        <aside className="sidebar">
          <section className="panel">
            <h2>Controls</h2>
            <div className="controls">
              <button
                className="btn btn-primary"
                onClick={handleInitialize}
                disabled={loading === 'init' || status?.initialized}
              >
                {loading === 'init' ? 'Initializing...' : 'Initialize Agent'}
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

            {error && <div className="error">{error}</div>}
          </section>

          <section className="panel">
            <h2>Status</h2>
            <div className="status-grid">
              <StatusItem
                label="State"
                value={
                  !status?.initialized
                    ? 'Not Ready'
                    : status.running
                    ? 'Running'
                    : 'Ready'
                }
                className={
                  !status?.initialized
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
