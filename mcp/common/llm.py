"""One place that decides which chat model the agents call.

A model is named by a spec string `provider:model`:

    openrouter:google/gemini-2.5-flash-lite      (default; Sahyog Care's model)
    openrouter:google/gemma-4-31b-it:free        (free open-weights model)
    openrouter:anthropic/claude-haiku-5.5        (any vendor, through OpenRouter)
    anthropic:claude-opus-5-5                    (direct to Anthropic)
    openai:gpt-5.4-mini                          (direct to OpenAI)
    deepseek:deepseek-chat                       (direct to DeepSeek)
    gemini:gemini-2.5-flash-lite                 (direct to Google AI Studio)
    custom:llama3.1                              (any OpenAI-compatible URL: Ollama, vLLM, Groq...)

A spec with no known provider prefix is treated as an OpenRouter model id, so
`google/gemma-4-31b-it:free` works too. Only the first colon splits provider from
model, which keeps OpenRouter's `:free` suffix intact.

OpenRouter alone covers Anthropic, OpenAI, DeepSeek, Google and the open-weights
models with one key. Direct providers are for when you need a vendor feature or
billing relationship OpenRouter does not give you.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv
from langchain_core.language_models import BaseChatModel

load_dotenv()

DEFAULT_MODEL = "openrouter:google/gemini-2.5-flash-lite"
OPENROUTER_URL = "https://openrouter.ai/api/v1"


@dataclass(frozen=True)
class Provider:
    kind: str  # "openai_compatible" | "anthropic" | "gemini"
    key_env: str
    base_url: str | None = None
    base_url_env: str | None = None


PROVIDERS: dict[str, Provider] = {
    "openrouter": Provider("openai_compatible", "OPENROUTER_API_KEY", OPENROUTER_URL),
    "openai": Provider("openai_compatible", "OPENAI_API_KEY"),
    "deepseek": Provider(
        "openai_compatible", "DEEPSEEK_API_KEY", "https://api.deepseek.com", "DEEPSEEK_BASE_URL"
    ),
    "custom": Provider("openai_compatible", "LLM_API_KEY", None, "LLM_BASE_URL"),
    "anthropic": Provider("anthropic", "ANTHROPIC_API_KEY"),
    "gemini": Provider("gemini", "GOOGLE_API_KEY"),
}


class LLMConfigError(RuntimeError):
    pass


def parse_spec(spec: str) -> tuple[str, str]:
    """Split `provider:model`. Unknown or missing provider means OpenRouter."""
    spec = spec.strip()
    head, sep, rest = spec.partition(":")
    if sep and head in PROVIDERS and rest:
        return head, rest
    return "openrouter", spec


def model_spec(role: str = "agent") -> str:
    """The configured spec for a role. `router` can use a cheaper model."""
    if role == "router" and os.getenv("LLM_ROUTER_MODEL"):
        return os.environ["LLM_ROUTER_MODEL"]
    return os.getenv("LLM_MODEL", DEFAULT_MODEL)


def _common_kwargs() -> dict:
    kwargs: dict = {"timeout": float(os.getenv("LLM_TIMEOUT", "60")), "max_retries": 2}
    # Only send temperature when asked: several reasoning models reject it.
    if os.getenv("LLM_TEMPERATURE"):
        kwargs["temperature"] = float(os.environ["LLM_TEMPERATURE"])
    return kwargs


def build_chat_model(spec: str | None = None, *, role: str = "agent", **overrides) -> BaseChatModel:
    provider_name, model = parse_spec(spec or model_spec(role))
    provider = PROVIDERS[provider_name]
    api_key = os.getenv(provider.key_env)
    if not api_key:
        raise LLMConfigError(
            f"{provider.key_env} is not set; it is needed for model '{provider_name}:{model}'."
        )
    kwargs = {**_common_kwargs(), **overrides}

    if provider.kind == "openai_compatible":
        from langchain_openai import ChatOpenAI

        base_url = (provider.base_url_env and os.getenv(provider.base_url_env)) or provider.base_url
        if provider_name == "custom" and not base_url:
            raise LLMConfigError("LLM_BASE_URL is required for the custom provider.")
        headers = {"X-Title": "mcp-langgraph-hub"} if provider_name == "openrouter" else None
        return ChatOpenAI(
            model=model,
            api_key=api_key,
            base_url=base_url,
            default_headers=headers,
            **kwargs,
        )

    if provider.kind == "anthropic":
        try:
            from langchain_anthropic import ChatAnthropic
        except ImportError as exc:  # optional extra
            raise LLMConfigError("Install the direct extra: uv sync --extra direct") from exc
        kwargs.pop("max_retries", None)
        return ChatAnthropic(model=model, api_key=api_key, max_tokens=16000, **kwargs)

    if provider.kind == "gemini":
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
        except ImportError as exc:
            raise LLMConfigError("Install the direct extra: uv sync --extra direct") from exc
        return ChatGoogleGenerativeAI(model=model, google_api_key=api_key, **kwargs)

    raise LLMConfigError(f"Unknown provider kind {provider.kind}")
