"""Route-provider contract tests for the training assistant's model calls.

The 2026-11-09 failure: plan-generate called Anthropic directly with the model
name the route registry publishes (`glm-5.3`), which is not an Anthropic model,
so the call 404'd. These tests pin the fix: the provider comes from the route.
"""
from __future__ import annotations

import json

import httpx
import pytest

from src import llm
from src.model_routes import TRAINING_ASSISTANT_COACH_ROUTE


def _registry(tmp_path, *, provider: str, surface: str, model: str, base_url: str) -> str:
    path = tmp_path / "cognition-presets.toml"
    path.write_text(
        f"""
[provider_surfaces.{surface}]
provider = "{provider}"
base_url = "{base_url}"
api_key_env = "TEST_ROUTE_KEY"
token_limit_parameter = "max_tokens"

[provider_surfaces.{surface}.request_body.thinking]
type = "disabled"

[model_routes."{TRAINING_ASSISTANT_COACH_ROUTE}"]
owner = "training-assistant"
surface = "{surface}"
provider = "{provider}"
model = "{model}"
max_tokens_default = 4096
""",
        encoding="utf-8",
    )
    return str(path)


def test_resolve_route_returns_the_provider_the_registry_names(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "PAIA_MODEL_ROUTE_REGISTRY_PATH",
        _registry(
            tmp_path,
            provider="zai",
            surface="zai_standard",
            model="glm-5.3",
            base_url="https://api.z.ai/api/paas/v4",
        ),
    )
    llm.reset_route_cache()

    route = llm.resolve_route(TRAINING_ASSISTANT_COACH_ROUTE)

    assert route.provider == "zai"
    assert route.model == "glm-5.3"
    assert route.base_url == "https://api.z.ai/api/paas/v4"
    assert route.api_key_env == "TEST_ROUTE_KEY"


@pytest.mark.asyncio
async def test_complete_posts_to_the_route_surface_not_anthropic(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "PAIA_MODEL_ROUTE_REGISTRY_PATH",
        _registry(
            tmp_path,
            provider="zai",
            surface="zai_standard",
            model="glm-5.3",
            base_url="https://api.z.ai/api/paas/v4",
        ),
    )
    monkeypatch.setenv("TEST_ROUTE_KEY", "not-a-real-key")
    llm.reset_route_cache()

    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": "the plan json"}}]},
        )

    text = await llm.complete(
        TRAINING_ASSISTANT_COACH_ROUTE,
        system="system prompt",
        user="user prompt",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    assert text == "the plan json"
    request = seen[0]
    assert str(request.url) == "https://api.z.ai/api/paas/v4/chat/completions"
    body = json.loads(request.content)
    assert body["model"] == "glm-5.3"
    assert body["max_tokens"] == 4096
    # Provider-required body switches from the surface still ride along.
    assert body["thinking"] == {"type": "disabled"}
    assert request.headers["authorization"] == "Bearer not-a-real-key"
    assert [m["role"] for m in body["messages"]] == ["system", "user"]


@pytest.mark.asyncio
async def test_complete_fails_loudly_when_the_route_key_is_missing(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "PAIA_MODEL_ROUTE_REGISTRY_PATH",
        _registry(
            tmp_path,
            provider="zai",
            surface="zai_standard",
            model="glm-5.3",
            base_url="https://api.z.ai/api/paas/v4",
        ),
    )
    monkeypatch.delenv("TEST_ROUTE_KEY", raising=False)
    llm.reset_route_cache()

    with pytest.raises(llm.ModelRouteError) as excinfo:
        await llm.complete(
            TRAINING_ASSISTANT_COACH_ROUTE,
            system="s",
            user="u",
            http_client=httpx.AsyncClient(
                transport=httpx.MockTransport(lambda r: httpx.Response(200, json={}))
            ),
        )

    assert "TEST_ROUTE_KEY" in str(excinfo.value)


@pytest.mark.asyncio
async def test_complete_surfaces_provider_errors_with_the_route_identity(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "PAIA_MODEL_ROUTE_REGISTRY_PATH",
        _registry(
            tmp_path,
            provider="zai",
            surface="zai_standard",
            model="glm-5.3",
            base_url="https://api.z.ai/api/paas/v4",
        ),
    )
    monkeypatch.setenv("TEST_ROUTE_KEY", "k")
    llm.reset_route_cache()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": {"message": "model not found"}})

    with pytest.raises(llm.ModelRouteError) as excinfo:
        await llm.complete(
            TRAINING_ASSISTANT_COACH_ROUTE,
            system="s",
            user="u",
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        )

    message = str(excinfo.value)
    assert "glm-5.3" in message
    assert "404" in message


@pytest.mark.asyncio
async def test_complete_falls_back_to_the_app_dotenv_for_the_route_key(tmp_path, monkeypatch):
    """The launchd job runs with a bare PATH; its provider key lives in api/.env."""
    monkeypatch.setenv(
        "PAIA_MODEL_ROUTE_REGISTRY_PATH",
        _registry(
            tmp_path,
            provider="zai",
            surface="zai_standard",
            model="glm-5.3",
            base_url="https://api.z.ai/api/paas/v4",
        ),
    )
    monkeypatch.delenv("TEST_ROUTE_KEY", raising=False)
    llm.reset_route_cache()
    (tmp_path / ".env").write_text('TEST_ROUTE_KEY="dotenv-value"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    text = await llm.complete(
        TRAINING_ASSISTANT_COACH_ROUTE,
        system="s",
        user="u",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    assert text == "ok"
    assert seen[0].headers["authorization"] == "Bearer dotenv-value"
