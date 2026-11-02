"""Read only process configuration; never read a secret file or emit settings."""

import os
from decimal import Decimal, InvalidOperation
from dataclasses import dataclass, field


@dataclass(repr=False)
class Settings:
    enabled: bool
    key: str = field(repr=False)
    transcription_model: str
    soap_model: str
    daily_budget: Decimal
    attempt_cap: Decimal
    max_seconds: int
    max_bytes: int


def settings():
    try:
        daily = Decimal(os.getenv("CONSULTATION_DAILY_BUDGET_USD", "1.00"))
        cap = Decimal(os.getenv("CONSULTATION_MAX_ATTEMPT_USD", "0.03"))
        seconds = int(os.getenv("CONSULTATION_AUDIO_MAX_SECONDS", "600"))
        size = int(os.getenv("CONSULTATION_AUDIO_MAX_BYTES", "20971520"))
        valid = (
            daily.is_finite()
            and cap.is_finite()
            and Decimal("0") < cap <= daily <= Decimal("100")
            and 0 < seconds <= 600
            and 0 < size <= 20971520
        )
    except (InvalidOperation, ValueError):
        daily, cap, seconds, size, valid = (
            Decimal("0"),
            Decimal("0"),
            600,
            20971520,
            False,
        )
    # The application authenticates only to its local proxy, never OpenRouter.
    proxy = proxy_settings()
    key = proxy.key
    return Settings(
        os.getenv("CONSULTATION_AI_ENABLED", "false").lower() == "true"
        and bool(key)
        and bool(proxy.base_url)
        and valid,
        key,
        os.getenv("CONSULTATION_TRANSCRIPTION_MODEL", "google/gemini-2.5-flash-lite"),
        os.getenv("CONSULTATION_SOAP_MODEL", "google/gemini-2.5-flash-lite"),
        daily,
        cap,
        seconds,
        size,
    )


@dataclass(repr=False)
class ProxySettings:
    base_url: str
    key: str = field(repr=False)


def proxy_settings():
    from urllib.parse import urlsplit

    base = os.getenv("AI_GATEWAY_BASE_URL", "http://litellm:4000").rstrip("/")
    parsed = urlsplit(base)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/v1"}
    ):
        base = ""
    return ProxySettings(
        base.removesuffix("/v1"), os.getenv("LITELLM_PROXY_KEY", "").strip()
    )


@dataclass(repr=False)
class MiaSettings:
    enabled: bool
    model: str
    daily_budget: Decimal
    attempt_cap: Decimal
    rate_per_minute: int
    valid: bool


def mia_settings():
    try:
        daily = Decimal(os.getenv("MIA_DAILY_BUDGET_USD", "0.50"))
        cap = Decimal(os.getenv("MIA_MAX_ATTEMPT_USD", "0.005"))
        rate = int(os.getenv("MIA_MAX_REQUESTS_PER_MINUTE", "20"))
        valid = (
            daily.is_finite()
            and cap.is_finite()
            and Decimal("0") < cap <= daily <= Decimal("100")
            and 1 <= rate <= 60
        )
    except (InvalidOperation, ValueError):
        daily, cap, rate, valid = Decimal("0"), Decimal("0"), 1, False
    return MiaSettings(
        os.getenv("MIA_AI_ENABLED", "false").lower() == "true",
        os.getenv("MIA_CLASSIFICATION_MODEL", "typesafe/jev-1.14"),
        daily,
        cap,
        rate,
        valid,
    )


@dataclass(repr=False)
class GuardrailSettings:
    enabled: bool
    model: str
    daily_budget: Decimal
    attempt_cap: Decimal
    rate_per_minute: int
    valid: bool


def guardrail_settings():
    try:
        daily = Decimal(os.getenv("GUARDRAIL_DAILY_BUDGET_USD", "0.50"))
        cap = Decimal(os.getenv("GUARDRAIL_MAX_ATTEMPT_USD", "0.005"))
        rate = int(os.getenv("GUARDRAIL_MAX_REQUESTS_PER_MINUTE", "30"))
        valid = (
            daily.is_finite()
            and cap.is_finite()
            and Decimal("0") < cap <= daily <= Decimal("100")
            and 1 <= rate <= 120
        )
    except (InvalidOperation, ValueError):
        daily, cap, rate, valid = Decimal("0"), Decimal("0"), 1, False
    return GuardrailSettings(
        os.getenv("GUARDRAIL_AI_ENABLED", "false").lower() == "true",
        os.getenv("GUARDRAIL_MODEL", "typesafe/jev-1.14"),
        daily,
        cap,
        rate,
        valid,
    )
