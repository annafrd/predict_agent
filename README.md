# Solana DeFi Price Prediction Agent

A proof-of-concept AI agent that fetches real-time SOL/USDC price data, runs ML inference for short-term price prediction, and uses LLM reasoning to output simulated trade recommendations.

## Requirements

- **Python 3.10+** (tested with Python 3.10, 3.11)
- **Poetry** for dependency management

## Architecture

```
+----------------+     +----------------+     +----------------+
|   CoinGecko    |---->|  Price Buffer  |---->|    Chronos     |
|      API       |     |  (120 points)  |     |   Predictor    |
+----------------+     +----------------+     +-------+--------+
                                                      |
                                                      v
+----------------+     +----------------+     +-------+--------+
|   Knowledge    |---->|      RAG       |---->|      Grok      |
|     Base       |     |   Retrieval    |     |   Reasoning    |
+----------------+     +----------------+     +-------+--------+
                                                      |
                                                      v
+----------------+     +----------------+     +-------+--------+
|   Guardrails   |---->|  Transaction   |---->|  JSON Logger   |
|     Check      |     |    Builder     |     |     Output     |
+----------------+     +----------------+     +----------------+
```

**Agent Loop:** Data Fetch → ML Prediction → LLM Reasoning → Guardrails → Simulated Output

## Features

- **Real-time Data**: Fetches SOL/USDC prices from CoinGecko API
- **ML Prediction**: Uses Amazon Chronos-T5-Small for probabilistic time-series forecasting
- **RAG Knowledge Base**: Curated Solana DeFi trading knowledge with FAISS retrieval
- **LLM Reasoning**: Grok API for intelligent trade recommendations
- **Safety Guardrails**: Volatility checks (price + RPC-based), confidence validation, position limits
- **Simulation Only**: Builds Solana transactions but never executes them

## Quick Start

### 1. Install Poetry (if not already installed)

```bash
# macOS / Linux
curl -sSL https://install.python-poetry.org | python3 -

# Or with pipx
pipx install poetry
```

### 2. Install Dependencies

```bash
# Clone and enter the project
cd predict_agent

# Install all dependencies
poetry install

# Or install with dev dependencies
poetry install --with dev
```

### 3. Configure Environment

```bash
cp .env.example .env
# Edit .env and add your GROK_API_KEY
```

### 4. Run the Agent

```bash
# Using Poetry
poetry run predict-agent --cycles 3 --interval 30

# Or activate the virtual environment first
poetry shell
python demo/run_agent.py --cycles 3 --interval 30

# Run with default settings
poetry run predict-agent

# Run indefinitely
poetry run predict-agent --cycles 0
```

### 5. Interactive Demo

```bash
# Start Jupyter with Poetry
poetry run jupyter notebook demo/demo.ipynb
```

## Project Structure

```
predict_agent/
├── README.md                     # This file
├── REPORT.md                     # Architecture report (required deliverable)
├── pyproject.toml                # Poetry configuration & dependencies
├── poetry.lock                   # Locked dependency versions
├── config.yaml                   # Configuration
├── .env.example                  # API keys template
├── src/
│   ├── data/
│   │   ├── coingecko_client.py   # CoinGecko API wrapper
│   │   ├── price_buffer.py       # Rolling price history
│   │   └── solana_rpc.py         # Solana RPC for on-chain volatility check
│   ├── ml/
│   │   ├── predictor.py          # Chronos model wrapper
│   │   └── preprocessor.py       # Data preprocessing
│   ├── agent/
│   │   ├── orchestrator.py       # Main agent loop
│   │   ├── grok_client.py        # Grok API integration
│   │   ├── rag.py                # RAG with knowledge base
│   │   └── guardrails.py         # Volatility/safety checks
│   ├── simulation/
│   │   ├── transaction_builder.py # Solana tx construction
│   │   └── logger.py             # JSON output logging
│   ├── knowledge/
│   │   └── solana_knowledge.py   # Hardcoded knowledge base
│   └── utils/
│       └── config.py             # Config loader
├── demo/
│   ├── run_agent.py              # Main entry point (CLI)
│   └── demo.ipynb                # Jupyter notebook demo
└── logs/                         # Output directory
```

## Configuration

Edit `config.yaml` to customize:

```yaml
data:
  primary_source: "coingecko"
  price_buffer_length: 120        # Number of price points to store
  rate_limit_delay: 2.1           # Seconds between API calls

ml:
  model: "amazon/chronos-t5-small"
  prediction_length: 10           # Steps ahead to predict
  device: "cpu"                   # Use "cuda" if GPU available

agent:
  grok_model: "grok-2-latest"
  rag_top_k: 3                    # Knowledge entries to retrieve
  loop_interval: 60               # Seconds between cycles

guardrails:
  volatility_threshold_warn: 0.05   # 5% - warning
  volatility_threshold_block: 0.10  # 10% - block trades
  max_position_pct: 0.10            # Max 10% position size
  enable_rpc_check: true            # Enable Solana RPC volatility check
```

## Sample Output

```json
{
  "timestamp": "2024-01-15T14:30:00Z",
  "data": {
    "source": "coingecko",
    "current_price": 95.42
  },
  "prediction": {
    "model": "amazon/chronos-t5-small",
    "predicted_price": 96.15,
    "confidence_interval": [94.80, 97.50],
    "predicted_change_pct": 0.76
  },
  "reasoning": {
    "recommendation": "BUY",
    "confidence": "MEDIUM",
    "suggested_position_size": 5,
    "explanation": "Predicted 0.76% upside with moderate confidence..."
  },
  "guardrails": {
    "volatility_check": "PASS",
    "rpc_volatility_check": "PASS",
    "final_result": "PASS"
  },
  "simulation": {
    "action": "BUY",
    "amount_usd": 500,
    "simulated_transaction": {
      "type": "jupiter_swap",
      "input_mint": "USDC",
      "output_mint": "SOL",
      "execution_status": "SIMULATED_ONLY"
    }
  }
}
```

## Components

### Data Module
- **CoinGeckoClient**: Fetches SOL/USDC prices with built-in rate limiting
- **SolanaRPCClient**: On-chain network volatility detection
- **PriceBuffer**: Rolling window buffer for ML input

### ML Module
- **PricePredictor**: Wrapper for Amazon Chronos-T5-Small
  - Zero-shot time-series forecasting
  - Probabilistic output with confidence intervals
  - Runs on CPU in 1-2 seconds

### Agent Module
- **GrokClient**: Grok API via OpenAI SDK compatibility
- **RAGRetriever**: FAISS + sentence-transformers for knowledge retrieval
- **Guardrails**: Safety checks for volatility, confidence, position sizing
- **Orchestrator**: Main control flow tying all components

### Knowledge Base
Curated trading knowledge covering:
- Solana block times and network performance
- Volatility thresholds (2%/5%/10% hourly)
- DEX mechanics (Jupiter, Raydium, slippage)
- Position sizing guidelines
- Market correlation patterns

### Simulation Module
- **TransactionBuilder**: Constructs Solana swap transactions (Jupiter-style)
- **SimulationLogger**: JSON logging of all decisions

## API Keys

| Key | Required | Source |
|-----|----------|--------|
| `GROK_API_KEY` | Optional* | [x.ai](https://x.ai) |
| `COINGECKO_API_KEY` | No | [CoinGecko](https://www.coingecko.com/en/api) |

*Without Grok API key, the agent uses fallback rule-based recommendations.

## Guardrails

The agent applies these safety checks:

1. **Price Volatility Check**
   - WARN if hourly price volatility > 5%
   - BLOCK if hourly price volatility > 10%

2. **RPC Network Volatility Check** (via Solana RPC)
   - BLOCK if network TPS > 3000 or slot time > 600ms
   - High network activity correlates with market volatility (liquidations, MEV)

3. **Confidence Check**
   - WARN if model confidence < 30%

4. **Position Size**
   - Auto-caps at 10% of portfolio

5. **Interval Width**
   - WARN if prediction interval > 10% of price

## Limitations

- **Simulation Only**: No real trades are executed
- **Historical Data**: CoinGecko free tier has limited historical granularity
- **Model**: Chronos-T5-Small is lightweight; larger models may improve accuracy
- **No Backtesting**: This is a PoC, not a production trading system

## Development

```bash
# Install with dev dependencies
poetry install --with dev

# Run tests
poetry run pytest tests/

# Format code
poetry run black src/ demo/

# Lint code
poetry run ruff check src/ demo/

# Start Jupyter for interactive development
poetry run jupyter notebook
```
