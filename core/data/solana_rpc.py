"""Solana RPC client for on-chain data and volatility checks."""
import time
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class SlotInfo(BaseModel):
    """Solana slot information."""
    slot: int
    timestamp: datetime
    block_time: Optional[float] = None


class RPCVolatilityCheck(BaseModel):
    """Result of RPC-based volatility check."""
    is_volatile: bool
    tps_current: float
    tps_threshold: float
    slot_time_ms: float
    network_congested: bool
    check_timestamp: datetime
    error: Optional[str] = None


class SolanaRPCClient:
    """Client for Solana RPC calls to check network conditions.

    Used for guardrail checks - high network activity often correlates
    with market volatility (liquidations, large trades, etc.)
    """

    DEFAULT_RPC = "https://api.mainnet-beta.solana.com"

    # Thresholds for volatility detection
    HIGH_TPS_THRESHOLD = 3000  # TPS above this suggests high activity
    SLOW_SLOT_TIME_MS = 600  # Slot time above this suggests congestion

    def __init__(self, rpc_url: Optional[str] = None):
        """Initialize the Solana RPC client.

        Args:
            rpc_url: Solana RPC endpoint URL.
        """
        self.rpc_url = rpc_url or self.DEFAULT_RPC
        self._client = None

    def _get_client(self):
        """Lazy load the Solana client."""
        if self._client is None:
            try:
                from solana.rpc.api import Client
                self._client = Client(self.rpc_url)
            except ImportError:
                raise ImportError(
                    "solana package required. Install with: pip install solana"
                )
        return self._client

    def get_recent_performance(self) -> dict:
        """Get recent network performance samples.

        Returns:
            Dict with TPS and slot timing information.
        """
        client = self._get_client()

        try:
            # Get recent performance samples
            response = client.get_recent_performance_samples(4)

            if response.value:
                samples = response.value
                # Calculate average TPS from recent samples
                total_txs = sum(s.num_transactions for s in samples)
                total_slots = sum(s.num_slots for s in samples)
                total_seconds = sum(s.sample_period_secs for s in samples)

                avg_tps = total_txs / total_seconds if total_seconds > 0 else 0
                avg_slot_time_ms = (total_seconds * 1000) / total_slots if total_slots > 0 else 400

                return {
                    "tps": avg_tps,
                    "slot_time_ms": avg_slot_time_ms,
                    "samples": len(samples),
                }
        except Exception as e:
            return {"error": str(e), "tps": 0, "slot_time_ms": 400}

        return {"tps": 0, "slot_time_ms": 400, "samples": 0}

    def get_slot_info(self) -> Optional[SlotInfo]:
        """Get current slot information.

        Returns:
            SlotInfo or None if unavailable.
        """
        client = self._get_client()

        try:
            slot_response = client.get_slot()
            slot = slot_response.value

            # Try to get block time
            block_time = None
            try:
                bt_response = client.get_block_time(slot)
                if bt_response.value:
                    block_time = float(bt_response.value)
            except Exception:
                pass

            return SlotInfo(
                slot=slot,
                timestamp=datetime.utcnow(),
                block_time=block_time,
            )
        except Exception:
            return None

    def check_network_volatility(self) -> RPCVolatilityCheck:
        """Check if network conditions suggest market volatility.

        High TPS and slow slot times often indicate:
        - Mass liquidations
        - Large swap activity
        - Bot activity (MEV, arbitrage)

        These correlate with price volatility.

        Returns:
            RPCVolatilityCheck with volatility assessment.
        """
        try:
            perf = self.get_recent_performance()

            if "error" in perf:
                return RPCVolatilityCheck(
                    is_volatile=False,  # Default to safe on error
                    tps_current=0,
                    tps_threshold=self.HIGH_TPS_THRESHOLD,
                    slot_time_ms=400,
                    network_congested=False,
                    check_timestamp=datetime.utcnow(),
                    error=perf["error"],
                )

            tps = perf.get("tps", 0)
            slot_time_ms = perf.get("slot_time_ms", 400)

            # Check conditions
            high_tps = tps > self.HIGH_TPS_THRESHOLD
            slow_slots = slot_time_ms > self.SLOW_SLOT_TIME_MS
            network_congested = high_tps or slow_slots

            # Consider volatile if network is congested
            is_volatile = network_congested

            return RPCVolatilityCheck(
                is_volatile=is_volatile,
                tps_current=tps,
                tps_threshold=self.HIGH_TPS_THRESHOLD,
                slot_time_ms=slot_time_ms,
                network_congested=network_congested,
                check_timestamp=datetime.utcnow(),
            )

        except Exception as e:
            return RPCVolatilityCheck(
                is_volatile=False,
                tps_current=0,
                tps_threshold=self.HIGH_TPS_THRESHOLD,
                slot_time_ms=400,
                network_congested=False,
                check_timestamp=datetime.utcnow(),
                error=str(e),
            )

    def is_healthy(self) -> bool:
        """Check if RPC endpoint is healthy.

        Returns:
            True if RPC is responsive.
        """
        try:
            client = self._get_client()
            response = client.get_health()
            return response.value == "ok"
        except Exception:
            return False
