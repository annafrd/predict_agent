"""Data preprocessing for ML inference."""
from typing import Optional

import numpy as np
import torch
from pydantic import BaseModel


class PreprocessedData(BaseModel):
    """Preprocessed data ready for model inference."""
    tensor: list  # Store as list for Pydantic, convert to tensor when needed
    original_prices: list[float]
    mean: float
    std: float
    last_price: float

    class Config:
        arbitrary_types_allowed = True


class DataPreprocessor:
    """Preprocessor for time-series data before ML inference."""

    def __init__(self, normalize: bool = True, min_length: int = 30):
        """Initialize the preprocessor.

        Args:
            normalize: Whether to normalize the data.
            min_length: Minimum required length of input data.
        """
        self.normalize = normalize
        self.min_length = min_length

    def preprocess(self, prices: np.ndarray) -> PreprocessedData:
        """Preprocess price data for model input.

        Args:
            prices: Array of price values.

        Returns:
            PreprocessedData with tensor and normalization parameters.

        Raises:
            ValueError: If input data is too short.
        """
        if len(prices) < self.min_length:
            raise ValueError(
                f"Input data too short: {len(prices)} < {self.min_length}"
            )

        # Calculate normalization parameters
        mean = float(np.mean(prices))
        std = float(np.std(prices))

        # Normalize if enabled
        if self.normalize and std > 0:
            normalized = (prices - mean) / std
        else:
            normalized = prices.copy()

        # Convert to tensor format expected by Chronos
        # Chronos expects shape (batch_size, sequence_length)
        tensor_data = torch.tensor(normalized, dtype=torch.float32).unsqueeze(0)

        return PreprocessedData(
            tensor=tensor_data.tolist(),
            original_prices=prices.tolist(),
            mean=mean,
            std=std,
            last_price=float(prices[-1]),
        )

    def denormalize(
        self,
        predictions: np.ndarray,
        mean: float,
        std: float
    ) -> np.ndarray:
        """Denormalize predictions back to original scale.

        Args:
            predictions: Normalized prediction values.
            mean: Original mean used for normalization.
            std: Original std used for normalization.

        Returns:
            Denormalized predictions.
        """
        if self.normalize and std > 0:
            return predictions * std + mean
        return predictions

    def calculate_returns(self, prices: np.ndarray) -> np.ndarray:
        """Calculate percentage returns from prices.

        Args:
            prices: Array of price values.

        Returns:
            Array of percentage returns.
        """
        return np.diff(prices) / prices[:-1] * 100

    def detect_outliers(
        self,
        prices: np.ndarray,
        threshold: float = 3.0
    ) -> np.ndarray:
        """Detect outliers using z-score method.

        Args:
            prices: Array of price values.
            threshold: Z-score threshold for outlier detection.

        Returns:
            Boolean array indicating outliers.
        """
        mean = np.mean(prices)
        std = np.std(prices)
        if std == 0:
            return np.zeros(len(prices), dtype=bool)
        z_scores = np.abs((prices - mean) / std)
        return z_scores > threshold
