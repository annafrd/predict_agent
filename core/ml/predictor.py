"""Price prediction using Amazon Chronos model."""
from typing import Optional

import numpy as np
import torch
from pydantic import BaseModel

from .preprocessor import DataPreprocessor


class PredictionResult(BaseModel):
    """Result of a price prediction."""
    model: str
    predicted_prices: list[float]
    predicted_price: float  # Single point prediction (median)
    confidence_interval_low: float
    confidence_interval_high: float
    predicted_change_pct: float
    current_price: float
    prediction_horizon: int
    confidence_score: float  # 0-1 based on interval width


class PricePredictor:
    """Price predictor using Amazon Chronos time-series model.

    Chronos-T5 is a pretrained probabilistic time-series forecasting model
    that works zero-shot on any time-series data.
    """

    def __init__(
        self,
        model_name: str = "amazon/chronos-t5-small",
        device: str = "cpu",
        num_samples: int = 20,
        prediction_length: int = 10,
    ):
        """Initialize the predictor.

        Args:
            model_name: HuggingFace model name for Chronos.
            device: Device to run inference on ('cpu' or 'cuda').
            num_samples: Number of samples for probabilistic prediction.
            prediction_length: Number of future steps to predict.
        """
        self.model_name = model_name
        self.device = device
        self.num_samples = num_samples
        self.prediction_length = prediction_length
        self.preprocessor = DataPreprocessor(normalize=False)  # Chronos handles normalization

        self._pipeline = None

    def _load_model(self) -> None:
        """Lazy load the Chronos model."""
        if self._pipeline is None:
            try:
                from chronos import ChronosPipeline

                self._pipeline = ChronosPipeline.from_pretrained(
                    self.model_name,
                    device_map=self.device,
                    dtype=torch.float32,
                )
            except ImportError:
                raise ImportError(
                    "chronos-forecasting is required. Install with: "
                    "pip install chronos-forecasting"
                )

    def predict(self, prices: np.ndarray) -> PredictionResult:
        """Generate price predictions.

        Args:
            prices: Array of historical prices.

        Returns:
            PredictionResult with predictions and confidence intervals.
        """
        self._load_model()

        # Prepare input tensor
        context = torch.tensor(prices, dtype=torch.float32).unsqueeze(0)

        # Generate probabilistic forecasts
        forecast = self._pipeline.predict(
            context,
            self.prediction_length,
            num_samples=self.num_samples,
        )

        # forecast shape: (batch_size, num_samples, prediction_length)
        forecast_np = forecast[0].numpy()  # (num_samples, prediction_length)

        # Calculate statistics across samples
        median_forecast = np.median(forecast_np, axis=0)
        low_forecast = np.percentile(forecast_np, 10, axis=0)
        high_forecast = np.percentile(forecast_np, 90, axis=0)

        # Use the final prediction point
        current_price = float(prices[-1])
        predicted_price = float(median_forecast[-1])
        conf_low = float(low_forecast[-1])
        conf_high = float(high_forecast[-1])

        # Calculate predicted change
        predicted_change_pct = ((predicted_price - current_price) / current_price) * 100

        # Calculate confidence score based on interval width
        interval_width = conf_high - conf_low
        relative_width = interval_width / current_price
        # Narrower intervals = higher confidence
        confidence_score = max(0.0, min(1.0, 1.0 - relative_width * 10))

        return PredictionResult(
            model=self.model_name,
            predicted_prices=median_forecast.tolist(),
            predicted_price=predicted_price,
            confidence_interval_low=conf_low,
            confidence_interval_high=conf_high,
            predicted_change_pct=predicted_change_pct,
            current_price=current_price,
            prediction_horizon=self.prediction_length,
            confidence_score=confidence_score,
        )

    def predict_with_scenarios(
        self,
        prices: np.ndarray
    ) -> dict:
        """Generate predictions with multiple scenarios.

        Args:
            prices: Array of historical prices.

        Returns:
            Dictionary with base prediction and scenarios.
        """
        base_prediction = self.predict(prices)

        # Calculate scenario probabilities from samples
        self._load_model()
        context = torch.tensor(prices, dtype=torch.float32).unsqueeze(0)
        forecast = self._pipeline.predict(
            context,
            self.prediction_length,
            num_samples=self.num_samples,
        )

        forecast_np = forecast[0].numpy()
        final_prices = forecast_np[:, -1]
        current_price = prices[-1]

        # Calculate scenario probabilities
        bullish_prob = np.mean(final_prices > current_price * 1.01)  # >1% up
        bearish_prob = np.mean(final_prices < current_price * 0.99)  # >1% down
        neutral_prob = 1.0 - bullish_prob - bearish_prob

        return {
            "prediction": base_prediction,
            "scenarios": {
                "bullish": {"probability": float(bullish_prob), "threshold": "1%+ gain"},
                "bearish": {"probability": float(bearish_prob), "threshold": "1%+ loss"},
                "neutral": {"probability": float(neutral_prob), "threshold": "±1%"},
            }
        }
