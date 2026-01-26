"""Main agent orchestrator tying all components together."""
import time
from datetime import datetime
from typing import Optional, Callable

from ..data.coingecko_client import CoinGeckoClient
from ..data.price_buffer import PriceBuffer
from ..ml.predictor import PricePredictor, PredictionResult
from ..knowledge.solana_knowledge import SolanaKnowledgeBase
from ..simulation.transaction_builder import TransactionBuilder
from ..simulation.logger import SimulationLogger, AgentCycleLog
from ..utils.config import Config, load_config

from .rag import RAGRetriever
from .grok_client import GrokClient, TradeRecommendation
from .guardrails import Guardrails, GuardrailsResult


class AgentOrchestrator:
    """Main orchestrator for the price prediction agent.

    Implements the agent loop:
    Data Fetch → ML Prediction → LLM Reasoning → Guardrails → Simulated Output
    """

    def __init__(self, config: Optional[Config] = None):
        """Initialize the agent orchestrator.

        Args:
            config: Configuration object. Loads from file if None.
        """
        self.config = config or load_config()

        # Initialize components
        self.data_client = CoinGeckoClient(
            api_key=self.config.coingecko_api_key,
            rate_limit_delay=self.config.data.rate_limit_delay,
        )

        self.price_buffer = PriceBuffer(
            max_length=self.config.data.price_buffer_length,
        )

        self.predictor = PricePredictor(
            model_name=self.config.ml.model,
            device=self.config.ml.device,
            num_samples=self.config.ml.num_samples,
            prediction_length=self.config.ml.prediction_length,
        )

        self.knowledge_base = SolanaKnowledgeBase()
        self.rag = RAGRetriever(
            knowledge_base=self.knowledge_base,
            top_k=self.config.agent.rag_top_k,
        )

        # Initialize Grok client if API key available
        self.grok_client = None
        if self.config.grok_api_key:
            self.grok_client = GrokClient(
                api_key=self.config.grok_api_key,
                model=self.config.agent.grok_model,
                base_url=self.config.agent.grok_base_url,
            )

        self.guardrails = Guardrails(
            volatility_threshold_warn=self.config.guardrails.volatility_threshold_warn,
            volatility_threshold_block=self.config.guardrails.volatility_threshold_block,
            confidence_threshold=self.config.guardrails.confidence_threshold,
            max_position_pct=self.config.guardrails.max_position_pct,
            rpc_url=self.config.solana_rpc_url,
            enable_rpc_check=self.config.guardrails.enable_rpc_check,
        )

        self.tx_builder = TransactionBuilder(
            default_slippage_bps=int(self.config.simulation.slippage_estimate * 10000),
        )

        self.logger = SimulationLogger()

        self._running = False
        self._log_callback: Optional[Callable[[str, str], None]] = None

    def set_log_callback(self, callback: Callable[[str, str], None]) -> None:
        """Set a callback for text log messages.

        Args:
            callback: Function that receives (level, message) for each log.
        """
        self._log_callback = callback

    def _log(self, message: str, level: str = "info") -> None:
        """Log a message, calling the callback if set.

        Args:
            message: The log message.
            level: Log level (info, warn, error, success).
        """
        print(message)
        if self._log_callback:
            self._log_callback(level, message)

    def initialize(self, fetch_historical: bool = True) -> None:
        """Initialize the agent by loading historical data.

        Args:
            fetch_historical: Whether to fetch historical prices.
        """
        self._log("Initializing agent...")

        if fetch_historical:
            self._log("Fetching historical price data...")
            try:
                historical = self.data_client.get_historical_prices(days=1)
                # Take last N points for buffer
                recent = historical[-self.config.data.price_buffer_length:]
                self.price_buffer.add_many(recent)
                self._log(f"Loaded {len(self.price_buffer)} historical price points", "success")
            except Exception as e:
                self._log(f"Warning: Could not fetch historical data: {e}", "warn")
                self._log("Will collect data from live prices...", "warn")

        # Pre-load ML model
        self._log("Loading ML model (this may take a moment)...")
        try:
            self.predictor._load_model()
            self._log("ML model loaded successfully", "success")
        except Exception as e:
            self._log(f"Warning: Could not pre-load ML model: {e}", "warn")

        # Pre-build RAG index
        self._log("Building RAG index...")
        try:
            self.rag._build_index()
            self._log("RAG index built successfully", "success")
        except Exception as e:
            self._log(f"Warning: Could not build RAG index: {e}", "warn")

        self._log("Initialization complete!", "success")

    def run_single_cycle(self) -> AgentCycleLog:
        """Run a single agent cycle.

        Returns:
            Log of the cycle.
        """
        start_time = time.time()
        errors = []

        # Step 1: Fetch current price
        price_data = None
        try:
            price_data = self.data_client.get_current_price()
            self.price_buffer.add(price_data)
            current_price = price_data.price
        except Exception as e:
            errors.append(f"Data fetch error: {e}")
            # Use last known price if available
            price_data = self.price_buffer.get_latest()
            current_price = price_data.price if price_data else 0

        data_section = {
            "source": price_data.source if price_data else "unknown",
            "current_price": current_price,
            "buffer_size": len(self.price_buffer),
        }

        # Get buffer stats for volatility
        buffer_stats = self.price_buffer.get_stats()
        volatility = buffer_stats.volatility_1h if buffer_stats else None

        # Step 2: ML Prediction
        prediction: Optional[PredictionResult] = None
        prediction_section = {}

        min_points = self.config.ml.min_prediction_points
        if self.price_buffer.is_ready(min_points=min_points):
            try:
                prices = self.price_buffer.get_prices()
                prediction = self.predictor.predict(prices)
                prediction_section = {
                    "model": prediction.model,
                    "predicted_price": prediction.predicted_price,
                    "confidence_interval": [
                        prediction.confidence_interval_low,
                        prediction.confidence_interval_high,
                    ],
                    "predicted_change_pct": prediction.predicted_change_pct,
                    "confidence_score": prediction.confidence_score,
                }
            except Exception as e:
                errors.append(f"Prediction error: {e}")
                prediction_section = {"error": str(e)}
        else:
            prediction_section = {
                "status": "waiting_for_data",
                "points_needed": min_points,
                "points_available": len(self.price_buffer),
            }

        # Step 3: RAG Retrieval + LLM Reasoning
        reasoning_section = {}
        recommendation: Optional[TradeRecommendation] = None

        if prediction and self.grok_client:
            try:
                # Get relevant knowledge
                rag_result = self.rag.retrieve_for_prediction(
                    predicted_change_pct=prediction.predicted_change_pct,
                    confidence=prediction.confidence_score,
                    volatility=volatility,
                )
                rag_context = self.rag.format_context(rag_result)

                # Get LLM recommendation
                recommendation = self.grok_client.analyze_prediction(
                    current_price=current_price,
                    predicted_price=prediction.predicted_price,
                    predicted_change_pct=prediction.predicted_change_pct,
                    confidence_interval=(
                        prediction.confidence_interval_low,
                        prediction.confidence_interval_high,
                    ),
                    model_confidence=prediction.confidence_score,
                    volatility=volatility,
                    rag_context=rag_context,
                )

                reasoning_section = {
                    "recommendation": recommendation.action,
                    "confidence": recommendation.confidence,
                    "suggested_position_size": recommendation.suggested_position_size_pct,
                    "explanation": recommendation.explanation,
                    "risk_factors": recommendation.risk_factors,
                    "rag_entries_used": len(rag_result.entries),
                }
            except Exception as e:
                errors.append(f"LLM reasoning error: {e}")
                reasoning_section = {"error": str(e)}
        elif prediction:
            # Fallback: simple rule-based recommendation
            if prediction.predicted_change_pct > 1 and prediction.confidence_score > 0.5:
                action = "BUY"
            elif prediction.predicted_change_pct < -1 and prediction.confidence_score > 0.5:
                action = "SELL"
            else:
                action = "HOLD"

            reasoning_section = {
                "recommendation": action,
                "confidence": "LOW",
                "suggested_position_size": 5,
                "explanation": f"Rule-based: {prediction.predicted_change_pct:+.2f}% predicted change",
                "risk_factors": ["No LLM analysis available"],
                "mode": "fallback_rules",
            }
            # Create a simple recommendation object for simulation
            recommendation = TradeRecommendation(
                action=action,
                confidence="LOW",
                suggested_position_size_pct=5,
                explanation=reasoning_section["explanation"],
                risk_factors=["No LLM analysis available"],
                raw_response="Fallback rule-based decision",
            )
        else:
            reasoning_section = {"status": "waiting_for_prediction"}

        # Step 4: Guardrails
        guardrails_section = {}
        guardrails_result: Optional[GuardrailsResult] = None

        if prediction and recommendation:
            try:
                guardrails_result = self.guardrails.run_all_checks(
                    volatility=volatility,
                    confidence=prediction.confidence_score,
                    position_size_pct=recommendation.suggested_position_size_pct,
                    interval_low=prediction.confidence_interval_low,
                    interval_high=prediction.confidence_interval_high,
                    current_price=current_price,
                )

                guardrails_section = {
                    "volatility_check": next(
                        (c.status.value for c in guardrails_result.checks if c.name == "volatility_check"),
                        "N/A"
                    ),
                    "rpc_volatility_check": next(
                        (c.status.value for c in guardrails_result.checks if c.name == "rpc_volatility_check"),
                        "N/A"
                    ),
                    "confidence_check": next(
                        (c.status.value for c in guardrails_result.checks if c.name == "confidence_check"),
                        "N/A"
                    ),
                    "position_check": next(
                        (c.status.value for c in guardrails_result.checks if c.name == "position_size_check"),
                        "N/A"
                    ),
                    "final_result": guardrails_result.final_status.value,
                    "should_trade": guardrails_result.should_trade,
                    "warnings": guardrails_result.warnings,
                    "blocks": guardrails_result.blocks,
                }
            except Exception as e:
                errors.append(f"Guardrails error: {e}")
                guardrails_section = {"error": str(e)}
        else:
            guardrails_section = {"status": "waiting_for_recommendation"}

        # Step 5: Simulation
        simulation_section = {}

        should_simulate = (
            recommendation is not None and
            guardrails_result is not None and
            guardrails_result.should_trade and
            recommendation.action != "HOLD"
        )

        if should_simulate:
            try:
                # Apply position cap
                capped_size = self.guardrails.apply_position_cap(
                    recommendation.suggested_position_size_pct
                )

                # Build simulated transaction
                tx = self.tx_builder.build_from_recommendation(
                    action=recommendation.action,
                    position_size_pct=capped_size,
                    portfolio_usd=self.config.simulation.default_portfolio_usd,
                    sol_price=current_price,
                )

                if tx:
                    simulation_section = {
                        "action": recommendation.action,
                        "amount_usd": tx.input_amount_display if tx.input_symbol == "USDC" else tx.expected_output_display,
                        "simulated_transaction": {
                            "type": tx.type,
                            "input_mint": tx.input_symbol,
                            "output_mint": tx.output_symbol,
                            "input_amount": tx.input_amount_display,
                            "expected_output": tx.expected_output_display,
                            "slippage_bps": tx.slippage_bps,
                            "execution_status": tx.execution_status,
                        },
                    }
            except Exception as e:
                errors.append(f"Simulation error: {e}")
                simulation_section = {"error": str(e)}
        elif recommendation and recommendation.action == "HOLD":
            simulation_section = {
                "action": "HOLD",
                "reason": "Recommendation is HOLD - no transaction needed",
            }
        elif guardrails_result and not guardrails_result.should_trade:
            simulation_section = {
                "action": "BLOCKED",
                "reason": "Trade blocked by guardrails",
                "blocks": guardrails_result.blocks,
            }
        else:
            simulation_section = {"status": "waiting_for_conditions"}

        # Calculate duration
        duration_ms = (time.time() - start_time) * 1000

        # Log the cycle
        log = self.logger.log_cycle(
            data=data_section,
            prediction=prediction_section,
            reasoning=reasoning_section,
            guardrails=guardrails_section,
            simulation=simulation_section,
            duration_ms=duration_ms,
            errors=errors,
        )

        return log

    def run_loop(
        self,
        num_cycles: Optional[int] = None,
        interval: Optional[int] = None,
        verbose: bool = True,
    ) -> list[AgentCycleLog]:
        """Run the agent loop.

        Args:
            num_cycles: Number of cycles to run. Runs indefinitely if None.
            interval: Seconds between cycles. Uses config default if None.
            verbose: Whether to print status updates.

        Returns:
            List of all cycle logs.
        """
        interval = interval or self.config.agent.loop_interval
        self._running = True
        logs = []

        cycle = 0
        while self._running:
            cycle += 1

            if verbose:
                self._log(f"Starting cycle {cycle} at {datetime.utcnow().isoformat()}")

            try:
                log = self.run_single_cycle()
                logs.append(log)

                if verbose:
                    print(SimulationLogger.format_log_for_display(log))

            except Exception as e:
                self._log(f"Cycle {cycle} failed with error: {e}", "error")

            # Check if we've reached the target number of cycles
            if num_cycles is not None and cycle >= num_cycles:
                self._log(f"Completed {num_cycles} cycles.", "success")
                break

            # Wait for next cycle
            if self._running and (num_cycles is None or cycle < num_cycles):
                if verbose:
                    self._log(f"Waiting {interval} seconds until next cycle...")
                time.sleep(interval)

        self._running = False
        return logs

    def stop(self) -> None:
        """Stop the agent loop."""
        self._running = False

    def get_status(self) -> dict:
        """Get current agent status.

        Returns:
            Status dictionary.
        """
        buffer_stats = self.price_buffer.get_stats()

        return {
            "running": self._running,
            "buffer_size": len(self.price_buffer),
            "buffer_ready": self.price_buffer.is_ready(),
            "latest_price": buffer_stats.latest_price if buffer_stats else None,
            "volatility_1h": buffer_stats.volatility_1h if buffer_stats else None,
            "total_cycles": self.logger.cycle_count,
            "grok_available": self.grok_client is not None,
            "log_file": str(self.logger.log_file),
        }
