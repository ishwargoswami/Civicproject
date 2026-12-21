"""Env-gated external LLM provider interface (disabled by default)."""
from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProviderConfig:
    enabled: bool = False
    provider_name: str = 'local-deterministic'
    timeout_seconds: float = 5.0
    max_output_tokens: int = 250
    max_request_cost_usd: float = 0.005


@dataclass(frozen=True)
class ProviderResult:
    used_external: bool
    provider_name: str
    text: Optional[str] = None
    latency_ms: int = 0
    estimated_cost_usd: float = 0.0
    note: str = 'External LLM disabled; using local deterministic/ML pipeline.'


class BaseLLMProvider:
    """Interface for optional external LLM enrichment hooks."""

    def __init__(self, config: ProviderConfig) -> None:
        self.config = config

    def complete(self, *, system_prompt: str, user_prompt: str) -> ProviderResult:
        raise NotImplementedError


class DisabledLLMProvider(BaseLLMProvider):
    """Default no-op provider ensuring zero paid network calls."""

    def complete(self, *, system_prompt: str, user_prompt: str) -> ProviderResult:
        return ProviderResult(
            used_external=False,
            provider_name='local-deterministic',
            text=None,
            latency_ms=0,
            estimated_cost_usd=0.0,
            note='External LLM disabled (AI_EXTERNAL_LLM_ENABLED is off).',
        )


def _is_truthy(raw: Optional[str]) -> bool:
    return (raw or '').strip().lower() in ('1', 'true', 'yes', 'on')


def load_provider_config() -> ProviderConfig:
    enabled = _is_truthy(os.getenv('AI_EXTERNAL_LLM_ENABLED', 'false'))
    timeout = float(os.getenv('AI_EXTERNAL_LLM_TIMEOUT_SEC', '5.0') or '5.0')
    budget = float(os.getenv('AI_EXTERNAL_LLM_MAX_COST_USD', '0.005') or '0.005')
    provider_name = os.getenv('AI_EXTERNAL_LLM_PROVIDER', 'disabled').strip().lower() or 'disabled'
    if not enabled:
        provider_name = 'local-deterministic'
    return ProviderConfig(
        enabled=enabled,
        provider_name=provider_name,
        timeout_seconds=max(0.5, min(timeout, 15.0)),
        max_request_cost_usd=max(0.0, min(budget, 0.1)),
    )


def get_llm_provider() -> BaseLLMProvider:
    """Return configured LLM provider; defaults to DisabledLLMProvider."""
    cfg = load_provider_config()
    if not cfg.enabled:
        return DisabledLLMProvider(cfg)

    # Intentional safe hook: no external HTTP SDK is called unless explicitly
    # wired and budgeted; return stubbed disabled result with logged intent.
    start = time.monotonic()
    logger.info(
        'AI external provider hook requested (%s, timeout=%.1fs, max_cost=$%.4f) — falling back safely.',
        cfg.provider_name,
        cfg.timeout_seconds,
        cfg.max_request_cost_usd,
    )
    elapsed_ms = int((time.monotonic() - start) * 1000)
    _ = elapsed_ms
    return DisabledLLMProvider(cfg)
