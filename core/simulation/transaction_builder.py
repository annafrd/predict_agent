"""Simulated Solana transaction builder."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


# Token mint addresses on Solana mainnet
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
SOL_MINT = "So11111111111111111111111111111111111111112"  # Wrapped SOL


class SwapInstruction(BaseModel):
    """Simulated swap instruction."""
    program: str = "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4"  # Jupiter
    input_mint: str
    output_mint: str
    input_amount: int  # In lamports/smallest unit
    minimum_output: int
    slippage_bps: int


class SimulatedTransaction(BaseModel):
    """Simulated Solana transaction."""
    type: str  # "jupiter_swap"
    created_at: datetime
    input_mint: str
    input_symbol: str
    output_mint: str
    output_symbol: str
    input_amount_raw: int
    input_amount_display: float
    expected_output_raw: int
    expected_output_display: float
    minimum_output_raw: int
    slippage_bps: int
    estimated_fee_sol: float
    instructions: list[SwapInstruction]
    execution_status: str = "SIMULATED_ONLY"


class TransactionBuilder:
    """Builder for simulated Solana swap transactions.

    This creates transaction structures similar to what would be sent
    to Solana, but marks them as simulated and never broadcasts them.
    """

    # Decimal places for common tokens
    DECIMALS = {
        USDC_MINT: 6,
        SOL_MINT: 9,
    }

    SYMBOLS = {
        USDC_MINT: "USDC",
        SOL_MINT: "SOL",
    }

    def __init__(
        self,
        default_slippage_bps: int = 50,  # 0.5%
        estimated_fee_sol: float = 0.000005,
    ):
        """Initialize the transaction builder.

        Args:
            default_slippage_bps: Default slippage in basis points.
            estimated_fee_sol: Estimated transaction fee in SOL.
        """
        self.default_slippage_bps = default_slippage_bps
        self.estimated_fee_sol = estimated_fee_sol

    def _to_raw_amount(self, amount: float, mint: str) -> int:
        """Convert display amount to raw (smallest unit).

        Args:
            amount: Display amount (e.g., 100.5 USDC).
            mint: Token mint address.

        Returns:
            Raw amount in smallest unit.
        """
        decimals = self.DECIMALS.get(mint, 9)
        return int(amount * (10 ** decimals))

    def _to_display_amount(self, raw_amount: int, mint: str) -> float:
        """Convert raw amount to display amount.

        Args:
            raw_amount: Amount in smallest unit.
            mint: Token mint address.

        Returns:
            Display amount.
        """
        decimals = self.DECIMALS.get(mint, 9)
        return raw_amount / (10 ** decimals)

    def build_buy_sol(
        self,
        usdc_amount: float,
        sol_price: float,
        slippage_bps: Optional[int] = None,
    ) -> SimulatedTransaction:
        """Build a simulated transaction to buy SOL with USDC.

        Args:
            usdc_amount: Amount of USDC to spend.
            sol_price: Current SOL price in USDC.
            slippage_bps: Slippage tolerance in basis points.

        Returns:
            SimulatedTransaction for the swap.
        """
        slippage_bps = slippage_bps or self.default_slippage_bps

        # Calculate expected output
        expected_sol = usdc_amount / sol_price
        minimum_sol = expected_sol * (1 - slippage_bps / 10000)

        # Convert to raw amounts
        usdc_raw = self._to_raw_amount(usdc_amount, USDC_MINT)
        expected_sol_raw = self._to_raw_amount(expected_sol, SOL_MINT)
        minimum_sol_raw = self._to_raw_amount(minimum_sol, SOL_MINT)

        instruction = SwapInstruction(
            input_mint=USDC_MINT,
            output_mint=SOL_MINT,
            input_amount=usdc_raw,
            minimum_output=minimum_sol_raw,
            slippage_bps=slippage_bps,
        )

        return SimulatedTransaction(
            type="jupiter_swap",
            created_at=datetime.utcnow(),
            input_mint=USDC_MINT,
            input_symbol="USDC",
            output_mint=SOL_MINT,
            output_symbol="SOL",
            input_amount_raw=usdc_raw,
            input_amount_display=usdc_amount,
            expected_output_raw=expected_sol_raw,
            expected_output_display=expected_sol,
            minimum_output_raw=minimum_sol_raw,
            slippage_bps=slippage_bps,
            estimated_fee_sol=self.estimated_fee_sol,
            instructions=[instruction],
            execution_status="SIMULATED_ONLY",
        )

    def build_sell_sol(
        self,
        sol_amount: float,
        sol_price: float,
        slippage_bps: Optional[int] = None,
    ) -> SimulatedTransaction:
        """Build a simulated transaction to sell SOL for USDC.

        Args:
            sol_amount: Amount of SOL to sell.
            sol_price: Current SOL price in USDC.
            slippage_bps: Slippage tolerance in basis points.

        Returns:
            SimulatedTransaction for the swap.
        """
        slippage_bps = slippage_bps or self.default_slippage_bps

        # Calculate expected output
        expected_usdc = sol_amount * sol_price
        minimum_usdc = expected_usdc * (1 - slippage_bps / 10000)

        # Convert to raw amounts
        sol_raw = self._to_raw_amount(sol_amount, SOL_MINT)
        expected_usdc_raw = self._to_raw_amount(expected_usdc, USDC_MINT)
        minimum_usdc_raw = self._to_raw_amount(minimum_usdc, USDC_MINT)

        instruction = SwapInstruction(
            input_mint=SOL_MINT,
            output_mint=USDC_MINT,
            input_amount=sol_raw,
            minimum_output=minimum_usdc_raw,
            slippage_bps=slippage_bps,
        )

        return SimulatedTransaction(
            type="jupiter_swap",
            created_at=datetime.utcnow(),
            input_mint=SOL_MINT,
            input_symbol="SOL",
            output_mint=USDC_MINT,
            output_symbol="USDC",
            input_amount_raw=sol_raw,
            input_amount_display=sol_amount,
            expected_output_raw=expected_usdc_raw,
            expected_output_display=expected_usdc,
            minimum_output_raw=minimum_usdc_raw,
            slippage_bps=slippage_bps,
            estimated_fee_sol=self.estimated_fee_sol,
            instructions=[instruction],
            execution_status="SIMULATED_ONLY",
        )

    def build_from_recommendation(
        self,
        action: str,
        position_size_pct: float,
        portfolio_usd: float,
        sol_price: float,
        slippage_bps: Optional[int] = None,
    ) -> Optional[SimulatedTransaction]:
        """Build a transaction based on a trade recommendation.

        Args:
            action: Trade action (BUY, SELL, HOLD).
            position_size_pct: Position size as percentage of portfolio.
            portfolio_usd: Total portfolio value in USD.
            sol_price: Current SOL price.
            slippage_bps: Slippage tolerance.

        Returns:
            SimulatedTransaction or None for HOLD.
        """
        if action == "HOLD":
            return None

        trade_amount_usd = portfolio_usd * (position_size_pct / 100)

        if action == "BUY":
            return self.build_buy_sol(trade_amount_usd, sol_price, slippage_bps)
        elif action == "SELL":
            sol_amount = trade_amount_usd / sol_price
            return self.build_sell_sol(sol_amount, sol_price, slippage_bps)

        return None
