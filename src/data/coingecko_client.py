"""CoinGecko API client for fetching SOL/USDC price data."""
import time
from datetime import datetime
from typing import Optional

from pycoingecko import CoinGeckoAPI
from pydantic import BaseModel


class PriceData(BaseModel):
    """Price data point."""
    timestamp: datetime
    price: float
    source: str = "coingecko"
    volume_24h: Optional[float] = None
    market_cap: Optional[float] = None


class CoinGeckoClient:
    """Client for fetching cryptocurrency prices from CoinGecko."""

    COIN_ID = "solana"
    VS_CURRENCY = "usd"

    def __init__(self, api_key: Optional[str] = None, rate_limit_delay: float = 2.1):
        """Initialize the CoinGecko client.

        Args:
            api_key: Optional CoinGecko API key for higher rate limits.
            rate_limit_delay: Minimum seconds between API calls.
        """
        self.api = CoinGeckoAPI()
        self.api_key = api_key
        self.rate_limit_delay = rate_limit_delay
        self._last_call_time: Optional[float] = None

    def _rate_limit(self) -> None:
        """Enforce rate limiting between API calls."""
        if self._last_call_time is not None:
            elapsed = time.time() - self._last_call_time
            if elapsed < self.rate_limit_delay:
                time.sleep(self.rate_limit_delay - elapsed)
        self._last_call_time = time.time()

    def get_current_price(self) -> PriceData:
        """Fetch current SOL price in USD.

        Returns:
            PriceData with current price information.
        """
        self._rate_limit()

        data = self.api.get_price(
            ids=self.COIN_ID,
            vs_currencies=self.VS_CURRENCY,
            include_24hr_vol=True,
            include_market_cap=True,
        )

        sol_data = data[self.COIN_ID]

        return PriceData(
            timestamp=datetime.utcnow(),
            price=sol_data[self.VS_CURRENCY],
            source="coingecko",
            volume_24h=sol_data.get(f"{self.VS_CURRENCY}_24h_vol"),
            market_cap=sol_data.get(f"{self.VS_CURRENCY}_market_cap"),
        )

    def get_historical_prices(self, days: int = 1) -> list[PriceData]:
        """Fetch historical price data.

        Args:
            days: Number of days of historical data (1-90 for minute granularity).

        Returns:
            List of PriceData points.
        """
        self._rate_limit()

        data = self.api.get_coin_market_chart_by_id(
            id=self.COIN_ID,
            vs_currency=self.VS_CURRENCY,
            days=days,
        )

        prices = []
        for timestamp_ms, price in data["prices"]:
            prices.append(PriceData(
                timestamp=datetime.utcfromtimestamp(timestamp_ms / 1000),
                price=price,
                source="coingecko",
            ))

        return prices

    def get_ohlc(self, days: int = 1) -> list[dict]:
        """Fetch OHLC candle data.

        Args:
            days: Number of days (1/7/14/30/90/180/365/max).

        Returns:
            List of OHLC candles.
        """
        self._rate_limit()

        data = self.api.get_coin_ohlc_by_id(
            id=self.COIN_ID,
            vs_currency=self.VS_CURRENCY,
            days=days,
        )

        candles = []
        for candle in data:
            timestamp_ms, open_price, high, low, close = candle
            candles.append({
                "timestamp": datetime.utcfromtimestamp(timestamp_ms / 1000),
                "open": open_price,
                "high": high,
                "low": low,
                "close": close,
            })

        return candles
