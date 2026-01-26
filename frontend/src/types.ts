export interface AgentStatus {
  initialized: boolean;
  initializing: boolean;
  init_error: string | null;
  running: boolean;
  buffer_size: number;
  buffer_ready: boolean;
  latest_price: number | null;
  volatility_1h: number | null;
  total_cycles: number;
  grok_available: boolean;
  log_file: string | null;
}

export interface CycleLog {
  timestamp: string;
  cycle_id: number;
  data: {
    source: string;
    current_price: number;
    buffer_size: number;
  };
  prediction: {
    model?: string;
    predicted_price?: number;
    confidence_interval?: [number, number];
    predicted_change_pct?: number;
    confidence_score?: number;
    status?: string;
    points_needed?: number;
    points_available?: number;
    error?: string;
  };
  reasoning: {
    recommendation?: string;
    confidence?: string;
    suggested_position_size?: number;
    explanation?: string;
    risk_factors?: string[];
    mode?: string;
    status?: string;
    error?: string;
  };
  guardrails: {
    volatility_check?: string;
    rpc_volatility_check?: string;
    confidence_check?: string;
    position_check?: string;
    final_result?: string;
    should_trade?: boolean;
    warnings?: string[];
    blocks?: string[];
    status?: string;
    error?: string;
  };
  simulation: {
    action?: string;
    amount_usd?: number;
    reason?: string;
    simulated_transaction?: {
      type: string;
      input_mint: string;
      output_mint: string;
      input_amount: number;
      expected_output: number;
      slippage_bps: number;
      execution_status: string;
    };
    status?: string;
    blocks?: string[];
    error?: string;
  };
  duration_ms: number | null;
  errors: string[];
}

export interface Session {
  filename: string;
  size_bytes: number;
  modified: number;
}
