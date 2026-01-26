"""Grok API client for LLM reasoning."""
from typing import Optional

from openai import OpenAI
from pydantic import BaseModel


class TradeRecommendation(BaseModel):
    """LLM-generated trade recommendation."""
    action: str  # BUY, SELL, HOLD
    confidence: str  # HIGH, MEDIUM, LOW
    suggested_position_size_pct: float
    explanation: str
    risk_factors: list[str]
    raw_response: str


class GrokClient:
    """Client for Grok API using OpenAI SDK compatibility."""

    SYSTEM_PROMPT = """You are an expert Solana DeFi trading analyst. Your role is to analyze
ML price predictions and market context to provide trading recommendations.

You must respond in a structured format with:
1. ACTION: BUY, SELL, or HOLD
2. CONFIDENCE: HIGH, MEDIUM, or LOW
3. POSITION_SIZE: Suggested position size as percentage (1-10)
4. EXPLANATION: Brief reasoning (2-3 sentences)
5. RISKS: Key risk factors (comma-separated list)

Be conservative with recommendations. When in doubt, recommend HOLD.
Consider volatility, prediction confidence, and market conditions."""

    def __init__(
        self,
        api_key: str,
        model: str = "grok-2-latest",
        base_url: str = "https://api.x.ai/v1",
    ):
        """Initialize the Grok client.

        Args:
            api_key: Grok API key.
            model: Model to use.
            base_url: API base URL.
        """
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model

    def analyze_prediction(
        self,
        current_price: float,
        predicted_price: float,
        predicted_change_pct: float,
        confidence_interval: tuple[float, float],
        model_confidence: float,
        volatility: Optional[float] = None,
        rag_context: Optional[str] = None,
    ) -> TradeRecommendation:
        """Analyze a price prediction and generate a trade recommendation.

        Args:
            current_price: Current SOL price.
            predicted_price: ML-predicted price.
            predicted_change_pct: Predicted percentage change.
            confidence_interval: (low, high) confidence bounds.
            model_confidence: ML model confidence score (0-1).
            volatility: Current market volatility if available.
            rag_context: Retrieved knowledge context.

        Returns:
            TradeRecommendation with action and reasoning.
        """
        # Build the analysis prompt
        prompt_parts = [
            f"## Current Market State",
            f"- Current SOL/USDC Price: ${current_price:.2f}",
            f"",
            f"## ML Prediction",
            f"- Predicted Price: ${predicted_price:.2f}",
            f"- Predicted Change: {predicted_change_pct:+.2f}%",
            f"- Confidence Interval: ${confidence_interval[0]:.2f} - ${confidence_interval[1]:.2f}",
            f"- Model Confidence Score: {model_confidence:.2f}",
        ]

        if volatility is not None:
            prompt_parts.extend([
                f"",
                f"## Market Volatility",
                f"- Current Volatility: {volatility*100:.2f}%",
            ])

        if rag_context:
            prompt_parts.extend([
                f"",
                f"## Relevant Knowledge",
                rag_context,
            ])

        prompt_parts.extend([
            f"",
            f"Based on the above analysis, provide your trading recommendation.",
            f"Remember to be conservative and consider all risk factors.",
        ])

        user_prompt = "\n".join(prompt_parts)

        # Call Grok API
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=500,
        )

        raw_response = response.choices[0].message.content

        # Parse the response
        return self._parse_response(raw_response)

    def _parse_response(self, response: str) -> TradeRecommendation:
        """Parse Grok's response into a structured recommendation.

        Args:
            response: Raw LLM response text.

        Returns:
            Parsed TradeRecommendation.
        """
        lines = response.strip().split("\n")

        action = "HOLD"
        confidence = "LOW"
        position_size = 5.0
        explanation = ""
        risks = []

        for line in lines:
            line_upper = line.upper()
            line_stripped = line.strip()

            if "ACTION:" in line_upper:
                if "BUY" in line_upper:
                    action = "BUY"
                elif "SELL" in line_upper:
                    action = "SELL"
                else:
                    action = "HOLD"

            elif "CONFIDENCE:" in line_upper:
                if "HIGH" in line_upper:
                    confidence = "HIGH"
                elif "MEDIUM" in line_upper or "MODERATE" in line_upper:
                    confidence = "MEDIUM"
                else:
                    confidence = "LOW"

            elif "POSITION_SIZE:" in line_upper or "POSITION SIZE:" in line_upper:
                # Extract number from line
                import re
                numbers = re.findall(r'\d+\.?\d*', line)
                if numbers:
                    position_size = min(10.0, max(1.0, float(numbers[0])))

            elif "EXPLANATION:" in line_upper:
                explanation = line_stripped.split(":", 1)[-1].strip()

            elif "RISKS:" in line_upper or "RISK:" in line_upper:
                risk_text = line_stripped.split(":", 1)[-1].strip()
                risks = [r.strip() for r in risk_text.split(",") if r.strip()]

        # If explanation is empty, use the whole response
        if not explanation:
            explanation = response[:200] + "..." if len(response) > 200 else response

        return TradeRecommendation(
            action=action,
            confidence=confidence,
            suggested_position_size_pct=position_size,
            explanation=explanation,
            risk_factors=risks if risks else ["Market uncertainty"],
            raw_response=response,
        )

    def health_check(self) -> bool:
        """Check if the Grok API is accessible.

        Returns:
            True if API is accessible, False otherwise.
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=5,
            )
            return True
        except Exception:
            return False
