"""Safety guardrails for trading decisions."""
from enum import Enum
from typing import Optional

from pydantic import BaseModel

from ..data.solana_rpc import SolanaRPCClient, RPCVolatilityCheck


class GuardrailStatus(str, Enum):
    """Status of a guardrail check."""
    PASS = "PASS"
    WARN = "WARN"
    BLOCK = "BLOCK"


class GuardrailCheck(BaseModel):
    """Result of a single guardrail check."""
    name: str
    status: GuardrailStatus
    message: str
    value: Optional[float] = None
    threshold: Optional[float] = None


class GuardrailsResult(BaseModel):
    """Aggregated result of all guardrail checks."""
    checks: list[GuardrailCheck]
    final_status: GuardrailStatus
    should_trade: bool
    warnings: list[str]
    blocks: list[str]


class Guardrails:
    """Safety guardrails for validating trading decisions."""

    def __init__(
        self,
        volatility_threshold_warn: float = 0.05,
        volatility_threshold_block: float = 0.10,
        confidence_threshold: float = 0.3,
        max_position_pct: float = 0.10,
        rpc_url: Optional[str] = None,
        enable_rpc_check: bool = True,
    ):
        """Initialize guardrails with thresholds.

        Args:
            volatility_threshold_warn: Volatility level to trigger warning.
            volatility_threshold_block: Volatility level to block trades.
            confidence_threshold: Minimum acceptable model confidence.
            max_position_pct: Maximum allowed position size as fraction.
            rpc_url: Solana RPC URL for on-chain volatility checks.
            enable_rpc_check: Whether to enable RPC-based volatility detection.
        """
        self.volatility_threshold_warn = volatility_threshold_warn
        self.volatility_threshold_block = volatility_threshold_block
        self.confidence_threshold = confidence_threshold
        self.max_position_pct = max_position_pct
        self.enable_rpc_check = enable_rpc_check

        # Initialize RPC client for on-chain volatility check
        self._rpc_client = None
        if enable_rpc_check:
            try:
                self._rpc_client = SolanaRPCClient(rpc_url)
            except Exception:
                pass  # RPC check will be skipped if client fails

    def check_volatility(self, volatility: Optional[float]) -> GuardrailCheck:
        """Check if market volatility is within acceptable bounds.

        Args:
            volatility: Current volatility measure (e.g., hourly std of returns).

        Returns:
            GuardrailCheck with status.
        """
        if volatility is None:
            return GuardrailCheck(
                name="volatility_check",
                status=GuardrailStatus.WARN,
                message="Volatility data unavailable - proceeding with caution",
            )

        if volatility >= self.volatility_threshold_block:
            return GuardrailCheck(
                name="volatility_check",
                status=GuardrailStatus.BLOCK,
                message=f"Extreme volatility detected: {volatility*100:.1f}% exceeds {self.volatility_threshold_block*100:.0f}% threshold",
                value=volatility,
                threshold=self.volatility_threshold_block,
            )

        if volatility >= self.volatility_threshold_warn:
            return GuardrailCheck(
                name="volatility_check",
                status=GuardrailStatus.WARN,
                message=f"High volatility: {volatility*100:.1f}% - consider reducing position size",
                value=volatility,
                threshold=self.volatility_threshold_warn,
            )

        return GuardrailCheck(
            name="volatility_check",
            status=GuardrailStatus.PASS,
            message=f"Volatility within acceptable range: {volatility*100:.1f}%",
            value=volatility,
        )

    def check_confidence(self, confidence: float) -> GuardrailCheck:
        """Check if model prediction confidence is acceptable.

        Args:
            confidence: Model confidence score (0-1).

        Returns:
            GuardrailCheck with status.
        """
        if confidence < self.confidence_threshold:
            return GuardrailCheck(
                name="confidence_check",
                status=GuardrailStatus.WARN,
                message=f"Low model confidence: {confidence:.2f} below {self.confidence_threshold:.2f} threshold",
                value=confidence,
                threshold=self.confidence_threshold,
            )

        return GuardrailCheck(
            name="confidence_check",
            status=GuardrailStatus.PASS,
            message=f"Model confidence acceptable: {confidence:.2f}",
            value=confidence,
        )

    def check_position_size(
        self,
        requested_pct: float,
    ) -> GuardrailCheck:
        """Check if requested position size is within limits.

        Args:
            requested_pct: Requested position size as percentage (0-100).

        Returns:
            GuardrailCheck with status, potentially modified position size.
        """
        requested_fraction = requested_pct / 100

        if requested_fraction > self.max_position_pct:
            return GuardrailCheck(
                name="position_size_check",
                status=GuardrailStatus.WARN,
                message=f"Position size {requested_pct:.1f}% exceeds max {self.max_position_pct*100:.0f}% - will be capped",
                value=requested_pct,
                threshold=self.max_position_pct * 100,
            )

        return GuardrailCheck(
            name="position_size_check",
            status=GuardrailStatus.PASS,
            message=f"Position size {requested_pct:.1f}% within limits",
            value=requested_pct,
        )

    def check_confidence_interval(
        self,
        interval_low: float,
        interval_high: float,
        current_price: float,
    ) -> GuardrailCheck:
        """Check if prediction confidence interval is reasonably narrow.

        Args:
            interval_low: Lower bound of prediction interval.
            interval_high: Upper bound of prediction interval.
            current_price: Current price for reference.

        Returns:
            GuardrailCheck with status.
        """
        interval_width = interval_high - interval_low
        relative_width = interval_width / current_price

        if relative_width > 0.10:  # More than 10% wide
            return GuardrailCheck(
                name="interval_width_check",
                status=GuardrailStatus.WARN,
                message=f"Wide prediction interval: {relative_width*100:.1f}% of price - high uncertainty",
                value=relative_width,
                threshold=0.10,
            )

        return GuardrailCheck(
            name="interval_width_check",
            status=GuardrailStatus.PASS,
            message=f"Prediction interval acceptable: {relative_width*100:.1f}% of price",
            value=relative_width,
        )

    def check_rpc_volatility(self) -> GuardrailCheck:
        """Check network volatility via Solana RPC.

        High network activity (TPS, slow slots) often correlates with
        market volatility due to liquidations, large trades, and MEV activity.

        Returns:
            GuardrailCheck with RPC-based volatility assessment.
        """
        if not self._rpc_client or not self.enable_rpc_check:
            return GuardrailCheck(
                name="rpc_volatility_check",
                status=GuardrailStatus.PASS,
                message="RPC check disabled or unavailable - skipped",
            )

        try:
            rpc_check = self._rpc_client.check_network_volatility()

            if rpc_check.error:
                return GuardrailCheck(
                    name="rpc_volatility_check",
                    status=GuardrailStatus.WARN,
                    message=f"RPC check failed: {rpc_check.error} - proceeding with caution",
                )

            if rpc_check.is_volatile:
                return GuardrailCheck(
                    name="rpc_volatility_check",
                    status=GuardrailStatus.BLOCK,
                    message=f"Network volatility detected via RPC: TPS={rpc_check.tps_current:.0f}, slot_time={rpc_check.slot_time_ms:.0f}ms",
                    value=rpc_check.tps_current,
                    threshold=rpc_check.tps_threshold,
                )

            return GuardrailCheck(
                name="rpc_volatility_check",
                status=GuardrailStatus.PASS,
                message=f"Network stable: TPS={rpc_check.tps_current:.0f}, slot_time={rpc_check.slot_time_ms:.0f}ms",
                value=rpc_check.tps_current,
            )

        except Exception as e:
            return GuardrailCheck(
                name="rpc_volatility_check",
                status=GuardrailStatus.WARN,
                message=f"RPC check exception: {str(e)[:50]} - proceeding with caution",
            )

    def run_all_checks(
        self,
        volatility: Optional[float],
        confidence: float,
        position_size_pct: float,
        interval_low: float,
        interval_high: float,
        current_price: float,
    ) -> GuardrailsResult:
        """Run all guardrail checks.

        Args:
            volatility: Current market volatility.
            confidence: Model confidence score.
            position_size_pct: Requested position size percentage.
            interval_low: Lower prediction interval bound.
            interval_high: Upper prediction interval bound.
            current_price: Current price.

        Returns:
            GuardrailsResult with all check results.
        """
        checks = [
            self.check_volatility(volatility),
            self.check_rpc_volatility(),  # RPC-based network volatility check
            self.check_confidence(confidence),
            self.check_position_size(position_size_pct),
            self.check_confidence_interval(interval_low, interval_high, current_price),
        ]

        # Aggregate results
        warnings = [c.message for c in checks if c.status == GuardrailStatus.WARN]
        blocks = [c.message for c in checks if c.status == GuardrailStatus.BLOCK]

        if blocks:
            final_status = GuardrailStatus.BLOCK
            should_trade = False
        elif warnings:
            final_status = GuardrailStatus.WARN
            should_trade = True  # Warnings don't block, just caution
        else:
            final_status = GuardrailStatus.PASS
            should_trade = True

        return GuardrailsResult(
            checks=checks,
            final_status=final_status,
            should_trade=should_trade,
            warnings=warnings,
            blocks=blocks,
        )

    def apply_position_cap(self, requested_pct: float) -> float:
        """Apply position size cap.

        Args:
            requested_pct: Requested position size percentage.

        Returns:
            Capped position size percentage.
        """
        max_pct = self.max_position_pct * 100
        return min(requested_pct, max_pct)
