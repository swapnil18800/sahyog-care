import pytest

from common.llm import OPENROUTER_URL, LLMConfigError, build_chat_model, model_spec, parse_spec


@pytest.mark.parametrize("spec,expected", [
    ("openrouter:google/gemini-2.5-flash-lite", ("openrouter", "google/gemini-2.5-flash-lite")),
    ("openrouter:google/gemma-4-31b-it:free", ("openrouter", "google/gemma-4-31b-it:free")),
    ("google/gemma-4-31b-it:free", ("openrouter", "google/gemma-4-31b-it:free")),
    ("anthropic:claude-opus-5-5", ("anthropic", "claude-opus-5-5")),
    ("deepseek:deepseek-chat", ("deepseek", "deepseek-chat")),
    ("custom:llama3.1", ("custom", "llama3.1")),
])
def test_parse_spec(spec, expected):
    assert parse_spec(spec) == expected


def test_default_is_sahyog_gemini_on_openrouter():
    assert model_spec() == "openrouter:google/gemini-2.5-flash-lite"


def test_router_model_override(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "openrouter:a/b")
    monkeypatch.setenv("LLM_ROUTER_MODEL", "openrouter:c/d:free")
    assert model_spec("agent") == "openrouter:a/b"
    assert model_spec("router") == "openrouter:c/d:free"


def test_openrouter_builds_openai_compatible_client(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    m = build_chat_model("openrouter:google/gemma-4-31b-it:free")
    assert type(m).__name__ == "ChatOpenAI"
    assert m.model_name == "google/gemma-4-31b-it:free"
    assert m.openai_api_base == OPENROUTER_URL


def test_missing_key_is_a_clear_error():
    with pytest.raises(LLMConfigError, match="OPENROUTER_API_KEY"):
        build_chat_model("openrouter:google/gemini-2.5-flash-lite")


def test_custom_provider_needs_base_url(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "x")
    with pytest.raises(LLMConfigError, match="LLM_BASE_URL"):
        build_chat_model("custom:llama3.1")
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost:11434/v1")
    assert build_chat_model("custom:llama3.1").openai_api_base == "http://localhost:11434/v1"


def test_deepseek_direct(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "x")
    assert build_chat_model("deepseek:deepseek-chat").openai_api_base == "https://api.deepseek.com"


def test_anthropic_and_gemini_direct(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setenv("GOOGLE_API_KEY", "x")
    assert type(build_chat_model("anthropic:claude-opus-5-5")).__name__ == "ChatAnthropic"
    assert type(build_chat_model("gemini:gemini-2.5-flash-lite")).__name__ == "ChatGoogleGenerativeAI"
