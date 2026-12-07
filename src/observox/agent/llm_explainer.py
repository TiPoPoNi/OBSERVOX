"""Optional privacy-preserving LLM explanation generator for recommendations.

Translates structured observational metrics into concise pedagogical explanations.
Strictly local-first with deterministic offline templating fallback. Never transmits
raw images, audio waveforms, student names, or identifying media to external APIs.
"""

from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.request
from typing import Dict

from observox.config.logging_config import get_logger
from observox.core.schemas.recommendation import Recommendation

logger = get_logger("observox.agent.llm")


class LLMRecommendationExplainer:
    """Provides natural language pedagogical explanations for structured recommendations.

    Operates in offline deterministic template mode by default. Connects to an external
    LLM API only if explicitly enabled and an API key is present in environment variables.
    """

    def __init__(
        self,
        enabled: bool = False,
        timeout_seconds: float = 3.0,
        max_tokens: int = 120,
    ) -> None:
        self.enabled = enabled or bool(os.getenv("ENABLE_LLM_EXPLAINER", "0") in ("1", "true", "True"))
        self.timeout_seconds = timeout_seconds
        self.max_tokens = max_tokens
        self._cache: Dict[str, str] = {}

    def _generate_cache_key(self, recommendation: Recommendation) -> str:
        """Create deterministic hash key from condition and supporting metrics."""
        content = f"{recommendation.condition}:{sorted(recommendation.supporting_metrics.items())}"
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    def generate_explanation(
        self,
        recommendation: Recommendation,
        session_type: str = "lecture",
    ) -> str:
        """Generate a natural language explanation for a recommendation.

        Falls back cleanly to offline templates if LLM is disabled, offline, or times out.

        Args:
            recommendation: Target Recommendation instance.
            session_type: Classroom setting (e.g. 'lecture', 'interactive_seminar').

        Returns:
            str: Concise, actionable natural language pedagogical explanation.
        """
        cache_key = self._generate_cache_key(recommendation)
        if cache_key in self._cache:
            return self._cache[cache_key]

        # Check if external LLM is enabled and configured
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not self.enabled or not api_key:
            offline_exp = self._generate_offline_template(recommendation, session_type)
            self._cache[cache_key] = offline_exp
            return offline_exp

        # Attempt privacy-preserving external call with strict timeout
        try:
            explanation = self._call_external_llm(recommendation, session_type, api_key)
            self._cache[cache_key] = explanation
            return explanation
        except Exception as exc:
            logger.warning("External LLM explanation failed (%s). Using offline fallback.", exc)
            return self._generate_offline_template(recommendation, session_type)

    def _call_external_llm(
        self,
        recommendation: Recommendation,
        session_type: str,
        api_key: str,
    ) -> str:
        """Make sanitized, media-free API call to LLM provider with strict timeout."""
        # Sanitized prompt contains ONLY aggregate numbers and condition name
        prompt = (
            f"You are a pedagogical assistant. Summarize this classroom observation in 2 concise sentences for the instructor:\n"
            f"Setting: {session_type}\n"
            f"Condition: {recommendation.condition}\n"
            f"Metrics: {recommendation.supporting_metrics}\n"
            f"Suggested Action: {recommendation.suggestion}\n"
            f"Provide only supportive, constructive advice. Do NOT speculate on student emotions or cognition."
        )

        # Gemini REST API endpoint
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"
        payload = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": self.max_tokens, "temperature": 0.2},
        }).encode("utf-8")

        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        if not url.startswith("https://"):
            raise ValueError("LLM endpoint URL must use HTTPS.")
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as response:  # noqa: S310
            res_data = json.loads(response.read().decode("utf-8"))
            candidates = res_data.get("candidates", [])
            if candidates:
                text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                if text.strip():
                    return text.strip()

        return self._generate_offline_template(recommendation, session_type)

    def _generate_offline_template(
        self,
        recommendation: Recommendation,
        session_type: str,
    ) -> str:
        """Deterministic offline templated explanation based strictly on observed metrics."""
        cond = recommendation.condition
        sugg = recommendation.suggestion

        if cond == "Sustained Low Classroom Activity":
            return (
                f"During this {session_type}, physical movement and acoustic participation have been quiet "
                f"for several intervals. {sugg}"
            )
        elif cond == "Elevated Classroom Ambient Noise":
            return (
                f"Room sound levels are significantly elevated in this {session_type}. "
                f"Consider signaling a structured transition before introducing the next topic."
            )
        elif cond == "Prolonged Classroom Silence":
            return (
                f"The classroom has been quiet while students are visually present. "
                f"If this {session_type} is intended to be conversational, pausing for a student question may help."
            )
        elif cond == "High Multimodal Interaction Interval":
            return (
                f"Concurrent vocal and physical collaboration is active in this {session_type}. "
                f"This represents an effective moment to solidify group conclusions."
            )
        elif cond == "Suboptimal Camera Visibility or Framing":
            return (
                "Camera framing or ambient lighting is suboptimal. Check that classroom lights are on and "
                "the camera is pointed toward the main seating area."
            )
        elif cond == "Sudden Classroom Activity Shift":
            return (
                "A rapid transition in room activity was detected. Verify that students have received "
                "clear instructions for the current activity segment."
            )

        return f"Observation: {recommendation.explanation} Suggested Action: {sugg}"
