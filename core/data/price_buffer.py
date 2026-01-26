"""Rolling price buffer for storing recent price history."""
from collections import deque
from datetime import datetime
from typing import Optional

import numpy as np
from pydantic import BaseModel

from .coingecko_client import PriceData


class BufferStats(BaseModel):
    """Statistics about the price buffer."""
    count: int
    mean: float
    std: float
    min: float
    max: float
    latest_price: float
    oldest_timestamp: datetime
    newest_timestamp: datetime
    volatility_1h: Optional[float] = None


class PriceBuffer:
    """Rolling buffer for storing price history.

    Maintains a fixed-size window of recent prices for ML inference.
    """

    def __init__(self, max_length: int = 120):
        """Initialize the price buffer.

        Args:
            max_length: Maximum number of price points to store.
        """
        self.max_length = max_length
        self._buffer: deque[PriceData] = deque(maxlen=max_length)

    def add(self, price_data: PriceData) -> None:
        """Add a new price point to the buffer.

        Args:
            price_data: Price data point to add.
        """
        self._buffer.append(price_data)

    def add_many(self, price_data_list: list[PriceData]) -> None:
        """Add multiple price points to the buffer.

        Args:
            price_data_list: List of price data points to add.
        """
        for price_data in price_data_list:
            self.add(price_data)

    def get_prices(self) -> np.ndarray:
        """Get all prices as a numpy array.

        Returns:
            Array of price values.
        """
        return np.array([p.price for p in self._buffer])

    def get_timestamps(self) -> list[datetime]:
        """Get all timestamps.

        Returns:
            List of timestamps.
        """
        return [p.timestamp for p in self._buffer]

    def get_latest(self) -> Optional[PriceData]:
        """Get the most recent price point.

        Returns:
            Latest PriceData or None if buffer is empty.
        """
        if not self._buffer:
            return None
        return self._buffer[-1]

    def get_stats(self) -> Optional[BufferStats]:
        """Calculate statistics about the buffered prices.

        Returns:
            BufferStats or None if buffer is empty.
        """
        if not self._buffer:
            return None

        prices = self.get_prices()

        # Calculate 1-hour volatility if we have enough data
        volatility_1h = None
        if len(prices) >= 60:
            recent_prices = prices[-60:]
            returns = np.diff(recent_prices) / recent_prices[:-1]
            volatility_1h = float(np.std(returns) * np.sqrt(60))

        return BufferStats(
            count=len(prices),
            mean=float(np.mean(prices)),
            std=float(np.std(prices)),
            min=float(np.min(prices)),
            max=float(np.max(prices)),
            latest_price=float(prices[-1]),
            oldest_timestamp=self._buffer[0].timestamp,
            newest_timestamp=self._buffer[-1].timestamp,
            volatility_1h=volatility_1h,
        )

    def is_ready(self, min_points: int = 60) -> bool:
        """Check if buffer has enough data for prediction.

        Args:
            min_points: Minimum number of points required.

        Returns:
            True if buffer has enough data.
        """
        return len(self._buffer) >= min_points

    def clear(self) -> None:
        """Clear all data from the buffer."""
        self._buffer.clear()

    def __len__(self) -> int:
        """Return the number of items in the buffer."""
        return len(self._buffer)
