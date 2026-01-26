"""Configuration loader for the prediction agent."""
import os
from pathlib import Path
from typing import Optional

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel


class DataConfig(BaseModel):
    """Data fetching configuration."""
    primary_source: str = "coingecko"
    price_buffer_length: int = 120
    rate_limit_delay: float = 2.1


class MLConfig(BaseModel):
    """ML model configuration."""
    model: str = "amazon/chronos-t5-small"
    prediction_length: int = 10
    device: str = "cpu"
    num_samples: int = 20
    min_prediction_points: int = 30


class AgentConfig(BaseModel):
    """Agent configuration."""
    grok_model: str = "grok-2-latest"
    grok_base_url: str = "https://api.x.ai/v1"
    rag_top_k: int = 3
    loop_interval: int = 60


class GuardrailsConfig(BaseModel):
    """Guardrails configuration."""
    volatility_threshold_warn: float = 0.05
    volatility_threshold_block: float = 0.10
    confidence_threshold: float = 0.3
    max_position_pct: float = 0.10
    enable_rpc_check: bool = True


class SimulationConfig(BaseModel):
    """Simulation configuration."""
    default_portfolio_usd: float = 10000
    slippage_estimate: float = 0.005


class Config(BaseModel):
    """Main configuration container."""
    data: DataConfig = DataConfig()
    ml: MLConfig = MLConfig()
    agent: AgentConfig = AgentConfig()
    guardrails: GuardrailsConfig = GuardrailsConfig()
    simulation: SimulationConfig = SimulationConfig()

    # Environment variables
    grok_api_key: Optional[str] = None
    coingecko_api_key: Optional[str] = None
    solana_rpc_url: str = "https://api.mainnet-beta.solana.com"


def load_config(config_path: Optional[str] = None) -> Config:
    """Load configuration from YAML file and environment variables.

    Args:
        config_path: Path to config.yaml file. If None, searches in standard locations.

    Returns:
        Config object with all settings.
    """
    # Load .env file
    load_dotenv()

    # Find config file
    if config_path is None:
        possible_paths = [
            Path("config.yaml"),
            Path(__file__).parent.parent.parent / "config.yaml",
        ]
        for path in possible_paths:
            if path.exists():
                config_path = str(path)
                break

    # Load YAML config
    config_dict = {}
    if config_path and Path(config_path).exists():
        with open(config_path, "r") as f:
            config_dict = yaml.safe_load(f) or {}

    # Create config object
    config = Config(
        data=DataConfig(**config_dict.get("data", {})),
        ml=MLConfig(**config_dict.get("ml", {})),
        agent=AgentConfig(**config_dict.get("agent", {})),
        guardrails=GuardrailsConfig(**config_dict.get("guardrails", {})),
        simulation=SimulationConfig(**config_dict.get("simulation", {})),
    )

    # Load environment variables
    config.grok_api_key = os.getenv("GROK_API_KEY")
    config.coingecko_api_key = os.getenv("COINGECKO_API_KEY")
    config.solana_rpc_url = os.getenv("SOLANA_RPC_URL", config.solana_rpc_url)

    return config
