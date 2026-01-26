"""JSON logging for simulation outputs."""
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel


class AgentCycleLog(BaseModel):
    """Complete log of one agent cycle."""
    timestamp: str
    cycle_id: int

    # Data section
    data: dict

    # ML prediction section
    prediction: dict

    # LLM reasoning section
    reasoning: dict

    # Guardrails section
    guardrails: dict

    # Simulation section
    simulation: dict

    # Metadata
    duration_ms: Optional[float] = None
    errors: list[str] = []


class SimulationLogger:
    """Logger for agent simulation outputs."""

    def __init__(
        self,
        log_dir: str = "logs",
        session_name: Optional[str] = None,
    ):
        """Initialize the simulation logger.

        Args:
            log_dir: Directory for log files.
            session_name: Optional session identifier.
        """
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)

        # Create session-specific log file
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        session_name = session_name or f"session_{timestamp}"
        self.log_file = self.log_dir / f"{session_name}.jsonl"

        self.cycle_count = 0
        self._logs: list[AgentCycleLog] = []

    def log_cycle(
        self,
        data: dict,
        prediction: dict,
        reasoning: dict,
        guardrails: dict,
        simulation: dict,
        duration_ms: Optional[float] = None,
        errors: Optional[list[str]] = None,
    ) -> AgentCycleLog:
        """Log a complete agent cycle.

        Args:
            data: Price data information.
            prediction: ML prediction results.
            reasoning: LLM reasoning and recommendation.
            guardrails: Guardrail check results.
            simulation: Simulated transaction details.
            duration_ms: Cycle duration in milliseconds.
            errors: Any errors that occurred.

        Returns:
            The logged AgentCycleLog.
        """
        self.cycle_count += 1

        log_entry = AgentCycleLog(
            timestamp=datetime.utcnow().isoformat() + "Z",
            cycle_id=self.cycle_count,
            data=data,
            prediction=prediction,
            reasoning=reasoning,
            guardrails=guardrails,
            simulation=simulation,
            duration_ms=duration_ms,
            errors=errors or [],
        )

        # Store in memory
        self._logs.append(log_entry)

        # Append to JSONL file
        with open(self.log_file, "a") as f:
            f.write(log_entry.model_dump_json() + "\n")

        return log_entry

    def get_last_log(self) -> Optional[AgentCycleLog]:
        """Get the most recent log entry.

        Returns:
            Last log entry or None if no logs.
        """
        if not self._logs:
            return None
        return self._logs[-1]

    def get_all_logs(self) -> list[AgentCycleLog]:
        """Get all log entries from this session.

        Returns:
            List of all log entries.
        """
        return self._logs.copy()

    def export_summary(self, output_path: Optional[str] = None) -> str:
        """Export a summary of the session.

        Args:
            output_path: Path for summary file. Auto-generated if None.

        Returns:
            Path to the summary file.
        """
        if output_path is None:
            output_path = str(self.log_file).replace(".jsonl", "_summary.json")

        # Calculate summary statistics
        total_cycles = len(self._logs)
        actions = {"BUY": 0, "SELL": 0, "HOLD": 0}
        guardrail_blocks = 0
        total_duration = 0

        for log in self._logs:
            action = log.reasoning.get("recommendation", "HOLD")
            actions[action] = actions.get(action, 0) + 1

            if log.guardrails.get("final_result") == "BLOCK":
                guardrail_blocks += 1

            if log.duration_ms:
                total_duration += log.duration_ms

        summary = {
            "session_file": str(self.log_file),
            "total_cycles": total_cycles,
            "action_counts": actions,
            "guardrail_blocks": guardrail_blocks,
            "avg_cycle_duration_ms": total_duration / total_cycles if total_cycles else 0,
            "first_cycle_time": self._logs[0].timestamp if self._logs else None,
            "last_cycle_time": self._logs[-1].timestamp if self._logs else None,
        }

        with open(output_path, "w") as f:
            json.dump(summary, f, indent=2)

        return output_path

    @staticmethod
    def format_log_for_display(log: AgentCycleLog) -> str:
        """Format a log entry for console display.

        Args:
            log: Log entry to format.

        Returns:
            Formatted string for display.
        """
        lines = [
            f"{'='*60}",
            f"Cycle #{log.cycle_id} - {log.timestamp}",
            f"{'='*60}",
            "",
            "📊 DATA:",
            f"  Source: {log.data.get('source', 'N/A')}",
            f"  Current Price: ${log.data.get('current_price', 0):.2f}",
            "",
            "🤖 PREDICTION:",
            f"  Model: {log.prediction.get('model', 'N/A')}",
            f"  Predicted Price: ${log.prediction.get('predicted_price', 0):.2f}",
            f"  Predicted Change: {log.prediction.get('predicted_change_pct', 0):+.2f}%",
            f"  Confidence Interval: ${log.prediction.get('confidence_interval', [0, 0])[0]:.2f} - ${log.prediction.get('confidence_interval', [0, 0])[1]:.2f}",
            "",
            "💭 REASONING:",
            f"  Recommendation: {log.reasoning.get('recommendation', 'N/A')}",
            f"  Confidence: {log.reasoning.get('confidence', 'N/A')}",
            f"  Position Size: {log.reasoning.get('suggested_position_size', 0)}%",
            f"  Explanation: {log.reasoning.get('explanation', 'N/A')[:100]}...",
            "",
            "🛡️ GUARDRAILS:",
            f"  Price Volatility: {log.guardrails.get('volatility_check', 'N/A')}",
            f"  RPC Volatility: {log.guardrails.get('rpc_volatility_check', 'N/A')}",
            f"  Final Result: {log.guardrails.get('final_result', 'N/A')}",
        ]

        if log.guardrails.get('warnings'):
            lines.append(f"  Warnings: {', '.join(log.guardrails['warnings'][:2])}")

        lines.extend([
            "",
            "📝 SIMULATION:",
            f"  Action: {log.simulation.get('action', 'N/A')}",
        ])

        if log.simulation.get('amount_usd'):
            lines.append(f"  Amount: ${log.simulation['amount_usd']:.2f}")

        if log.simulation.get('simulated_transaction'):
            tx = log.simulation['simulated_transaction']
            lines.append(f"  Transaction: {tx.get('type', 'N/A')} ({tx.get('execution_status', 'N/A')})")

        if log.duration_ms:
            lines.append(f"\n⏱️ Duration: {log.duration_ms:.0f}ms")

        return "\n".join(lines)
