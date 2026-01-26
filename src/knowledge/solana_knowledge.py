"""Hardcoded knowledge base for Solana DeFi trading."""
from pydantic import BaseModel


class KnowledgeEntry(BaseModel):
    """A single knowledge base entry."""
    id: str
    category: str
    title: str
    content: str
    tags: list[str]


class SolanaKnowledgeBase:
    """Curated knowledge base for Solana DeFi trading decisions."""

    def __init__(self):
        """Initialize the knowledge base with hardcoded entries."""
        self.entries = self._build_knowledge_base()

    def _build_knowledge_base(self) -> list[KnowledgeEntry]:
        """Build the knowledge base entries."""
        return [
            # Solana Network Fundamentals
            KnowledgeEntry(
                id="solana_block_time",
                category="network",
                title="Solana Block Time",
                content=(
                    "Solana has an average block time of approximately 400 milliseconds, "
                    "making it one of the fastest blockchains. This enables near-instant "
                    "transaction finality, which is crucial for DeFi trading where timing matters. "
                    "Transactions typically confirm within 1-2 seconds."
                ),
                tags=["solana", "performance", "block_time", "speed"],
            ),
            KnowledgeEntry(
                id="solana_tps",
                category="network",
                title="Solana Transaction Throughput",
                content=(
                    "Solana can theoretically process up to 65,000 transactions per second (TPS), "
                    "though real-world performance is typically 2,000-4,000 TPS. High throughput "
                    "reduces congestion and keeps transaction fees low, usually under $0.001 per transaction."
                ),
                tags=["solana", "performance", "tps", "fees"],
            ),

            # Volatility Guidelines
            KnowledgeEntry(
                id="volatility_low",
                category="volatility",
                title="Low Volatility Trading Conditions",
                content=(
                    "When hourly volatility is below 2%, market conditions are considered stable. "
                    "This is favorable for executing larger trades with tighter slippage tolerance. "
                    "Position sizes can be increased and limit orders work well."
                ),
                tags=["volatility", "trading", "low_risk"],
            ),
            KnowledgeEntry(
                id="volatility_moderate",
                category="volatility",
                title="Moderate Volatility Trading Conditions",
                content=(
                    "When hourly volatility is between 2-5%, exercise caution. Use smaller position "
                    "sizes (5-7% of portfolio max), increase slippage tolerance to 1-2%, and prefer "
                    "market orders over limit orders for guaranteed execution."
                ),
                tags=["volatility", "trading", "medium_risk"],
            ),
            KnowledgeEntry(
                id="volatility_high",
                category="volatility",
                title="High Volatility Trading Conditions",
                content=(
                    "When hourly volatility exceeds 5%, consider reducing position sizes to 3-5% max "
                    "or avoiding new positions entirely. If volatility exceeds 10%, it's generally "
                    "advisable to hold and wait for conditions to stabilize. High volatility increases "
                    "slippage risk and can trigger cascading liquidations."
                ),
                tags=["volatility", "trading", "high_risk", "caution"],
            ),

            # DEX Mechanics
            KnowledgeEntry(
                id="jupiter_aggregator",
                category="dex",
                title="Jupiter Aggregator",
                content=(
                    "Jupiter is Solana's leading DEX aggregator, routing trades across multiple "
                    "liquidity sources (Raydium, Orca, Meteora, etc.) to find the best price. "
                    "It typically achieves 0.1-0.5% better execution than single DEX trades. "
                    "Jupiter supports limit orders, DCA, and perpetual trading."
                ),
                tags=["jupiter", "dex", "aggregator", "routing"],
            ),
            KnowledgeEntry(
                id="raydium_amm",
                category="dex",
                title="Raydium AMM",
                content=(
                    "Raydium is a major Solana AMM with concentrated liquidity pools. It offers "
                    "deep liquidity for SOL/USDC pairs with typical spreads of 0.05-0.1%. "
                    "Raydium pools use a constant product formula (x*y=k) with fee tiers of "
                    "0.01%, 0.05%, 0.25%, and 1%."
                ),
                tags=["raydium", "dex", "amm", "liquidity"],
            ),
            KnowledgeEntry(
                id="slippage_guide",
                category="dex",
                title="Slippage Guidelines",
                content=(
                    "Slippage is the difference between expected and executed price. For SOL/USDC: "
                    "- Trades under $10K: 0.1-0.3% slippage is normal "
                    "- Trades $10K-$100K: 0.3-0.5% slippage expected "
                    "- Trades over $100K: Consider splitting into smaller orders "
                    "Set slippage tolerance 0.5% above expected to avoid failed transactions."
                ),
                tags=["slippage", "trading", "execution", "dex"],
            ),

            # Position Sizing
            KnowledgeEntry(
                id="position_sizing_conservative",
                category="risk_management",
                title="Conservative Position Sizing",
                content=(
                    "For conservative trading, limit individual positions to 5-10% of portfolio. "
                    "Never risk more than 2% of portfolio on a single trade idea. This allows "
                    "surviving multiple consecutive losses while maintaining capital for recovery."
                ),
                tags=["position_size", "risk", "conservative"],
            ),
            KnowledgeEntry(
                id="position_sizing_aggressive",
                category="risk_management",
                title="Aggressive Position Sizing",
                content=(
                    "Aggressive traders may use 15-25% position sizes, but this requires high "
                    "confidence (>80%) in the trade and tight stop-losses. Only suitable for "
                    "clear breakout patterns with strong volume confirmation."
                ),
                tags=["position_size", "risk", "aggressive"],
            ),

            # Market Conditions
            KnowledgeEntry(
                id="trend_following",
                category="strategy",
                title="Trend Following Guidelines",
                content=(
                    "When SOL shows a clear trend (>3% move in one direction over 4 hours), "
                    "trend-following strategies outperform mean-reversion. Enter on pullbacks "
                    "of 0.5-1% and use trailing stops at 2% below recent high."
                ),
                tags=["trend", "strategy", "momentum"],
            ),
            KnowledgeEntry(
                id="mean_reversion",
                category="strategy",
                title="Mean Reversion Guidelines",
                content=(
                    "In ranging markets (volatility <2%, no clear trend), mean-reversion works well. "
                    "Buy at -1.5 standard deviations from 4-hour mean, sell at +1.5 SD. "
                    "Set stop-loss at -2.5 SD to limit downside."
                ),
                tags=["mean_reversion", "strategy", "ranging"],
            ),

            # SOL-Specific Knowledge
            KnowledgeEntry(
                id="sol_correlation",
                category="market",
                title="SOL Market Correlations",
                content=(
                    "SOL typically correlates 0.7-0.85 with BTC and 0.8-0.9 with ETH. "
                    "During risk-off events, SOL often drops 1.5-2x more than BTC. "
                    "SOL shows higher beta, making it suitable for amplified directional bets."
                ),
                tags=["sol", "correlation", "btc", "eth", "beta"],
            ),
            KnowledgeEntry(
                id="sol_liquidity",
                category="market",
                title="SOL/USDC Liquidity Profile",
                content=(
                    "SOL/USDC is highly liquid with $50-100M daily DEX volume on Solana. "
                    "Best liquidity hours: 14:00-22:00 UTC (US market hours). "
                    "Weekends typically see 30-40% lower volume and wider spreads."
                ),
                tags=["sol", "usdc", "liquidity", "volume"],
            ),

            # Trading Psychology
            KnowledgeEntry(
                id="fomo_warning",
                category="psychology",
                title="FOMO Prevention",
                content=(
                    "After a rapid price increase (>5% in 1 hour), avoid chasing. "
                    "Statistics show buying after such moves has negative expected value. "
                    "Wait for consolidation or a 1-2% pullback before entering."
                ),
                tags=["psychology", "fomo", "discipline"],
            ),
        ]

    def get_all_entries(self) -> list[KnowledgeEntry]:
        """Get all knowledge base entries."""
        return self.entries

    def get_by_category(self, category: str) -> list[KnowledgeEntry]:
        """Get entries filtered by category."""
        return [e for e in self.entries if e.category == category]

    def get_by_tags(self, tags: list[str]) -> list[KnowledgeEntry]:
        """Get entries that match any of the given tags."""
        return [
            e for e in self.entries
            if any(tag in e.tags for tag in tags)
        ]

    def search(self, query: str) -> list[KnowledgeEntry]:
        """Simple keyword search in titles and content."""
        query_lower = query.lower()
        return [
            e for e in self.entries
            if query_lower in e.title.lower() or query_lower in e.content.lower()
        ]

    def get_texts_for_embedding(self) -> list[tuple[str, str]]:
        """Get (id, text) pairs for creating embeddings."""
        return [
            (e.id, f"{e.title}\n{e.content}")
            for e in self.entries
        ]
