# Solana DeFi Price Prediction Agent

A proof-of-concept AI agent that fetches real-time SOL/USDC price data, runs ML inference for short-term price prediction, and uses LLM reasoning to output simulated trade recommendations.

## Project Structure

```
predict_agent/
├── backend/           # FastAPI server
├── cli/               # Command-line interface
├── core/              # Core business logic
│   ├── agent/         # Orchestrator, Grok client, RAG, guardrails
│   ├── data/          # CoinGecko client, price buffer, Solana RPC
│   ├── knowledge/     # Solana knowledge base
│   ├── ml/            # ML predictor, preprocessor
│   ├── simulation/    # Transaction builder, logger
│   └── utils/         # Config loading
├── frontend/          # React dashboard
├── config.yaml
└── pyproject.toml
```

## Quick Start

```bash
# Install dependencies
poetry install

# Configure environment
cp .env.example .env
# Edit .env and add your GROK_API_KEY

# Run the CLI agent
poetry run predict-agent --cycles 3 --interval 30
```

## Running the Web Dashboard

**Terminal 1 - Backend:**
```bash
poetry run uvicorn backend.api:app --reload --port 8000
```

**Terminal 2 - Frontend:**
```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 in your browser.

### Realtime Updates

The dashboard uses WebSocket for realtime log streaming. New cycle results appear instantly without polling. A connection indicator in the header shows:
- **Live** - Connected and receiving updates in realtime
- **Reconnecting...** - Connection lost, auto-reconnecting

## CLI Usage

```bash
# Run 3 cycles with 30 second intervals
poetry run predict-agent --cycles 3 --interval 30

# Run indefinitely with default settings
poetry run predict-agent --cycles 0

# Run in quiet mode
poetry run predict-agent --cycles 5 --quiet

# Use custom config
poetry run predict-agent --config /path/to/config.yaml
```

## Configuration

Edit `config.yaml` to customize:

```yaml
data:
  primary_source: "coingecko"
  price_buffer_length: 120
  rate_limit_delay: 2.1

ml:
  model: "amazon/chronos-t5-small"
  prediction_length: 10
  device: "cpu"
  num_samples: 20
  min_prediction_points: 30

agent:
  grok_model: "grok-2-latest"
  grok_base_url: "https://api.x.ai/v1"
  rag_top_k: 3
  loop_interval: 60

guardrails:
  volatility_threshold_warn: 0.05
  volatility_threshold_block: 0.10
  confidence_threshold: 0.3
  max_position_pct: 0.10
  enable_rpc_check: true

simulation:
  default_portfolio_usd: 10000
  slippage_estimate: 0.005
```

## Sample Output

```json
{
  "timestamp": "2026-01-26T14:30:00Z",
  "current_price": 95.42,
  "prediction": {
    "predicted_price": 96.15,
    "predicted_change_pct": 0.76
  },
  "reasoning": {
    "recommendation": "BUY",
    "confidence": "MEDIUM"
  },
  "guardrails": {
    "final_result": "PASS"
  }
}
```

## API Keys

| Key | Required | Source |
|-----|----------|--------|
| `GROK_API_KEY` | Optional* | [x.ai](https://x.ai) |
| `COINGECKO_API_KEY` | No | [CoinGecko](https://www.coingecko.com/en/api) |

*Without Grok API key, the agent uses fallback rule-based recommendations.
