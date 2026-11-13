"""Route-aware model completion for the training assistant.

The route registry (paia-agent-runtime/config/cognition-presets.toml) owns which
provider and model serve each call site. This module is the only place that
turns a route id into an HTTP call, so a provider switch in the registry never
needs a code change here.

2026-11-09 regression this prevents: `plan_generate` built an Anthropic client
and passed it the route's model name (`glm-5.3`) — not an Anthropic model — so
the weekly plan job 404'd every run.
"""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx

TRAINING_ASSISTANT_COACH_ROUTE = "training_assistant.coach"
_REGISTRY_ENV_VAR = "PAIA_MODEL_ROUTE_REGISTRY_PATH"
_OPENAI_COMPATIBLE_PROVIDERS = frozenset(
    {"zai", "lunaroute", "openrouter", "openai", "atlascloud", "xai", "groq", "gemini"}
)
_HTTP_TIMEOUT_SECONDS = 180.0


class ModelRouteError(RuntimeError):
    """Raised when a route cannot be resolved or its provider call fails."""


@dataclass(frozen=True)
class RouteSurface:
    """One resolved route: which model, served by which provider surface."""

    route_id: str
    provider: str
    surface_name: str
    model: str
    base_url: str | None
    api_key_env: str | None
    max_tokens_default: int = 2048
    token_limit_parameter: str = "max_tokens"
    request_body: dict[str, Any] = field(default_factory=dict)


def resolve_route(route_id: str) -> RouteSurface:
    """Resolve a route id to its provider surface and model."""
    routes = _load_registry()
    key = route_id.strip().lower()
    route = routes["model_routes"].get(key)
    if not isinstance(route, dict):
        raise ModelRouteError(f"Unknown model route: {route_id!r}")
    model = str(route.get("model", "")).strip()
    if not model:
        raise ModelRouteError(f"Model route {route_id!r} does not define a model")
    geometry = _geometry_for(route)
    surface_name = str(route.get("surface") or geometry.get("surface") or "").strip()
    surfaces = routes["provider_surfaces"]
    surface = surfaces.get(surface_name) if surface_name else None
    if not isinstance(surface, dict):
        raise ModelRouteError(
            f"Model route {route_id!r} names surface {surface_name!r}, which the registry "
            "does not define"
        )
    return RouteSurface(
        route_id=key,
        provider=str(geometry.get("provider") or surface.get("provider") or "").strip(),
        surface_name=surface_name,
        model=model,
        base_url=_optional_str(surface.get("base_url")),
        api_key_env=_optional_str(surface.get("api_key_env")),
        max_tokens_default=int(route.get("max_tokens_default") or 2048),
        token_limit_parameter=str(surface.get("token_limit_parameter") or "max_tokens"),
        request_body={
            str(k): v
            for k, v in (surface.get("request_body") or {}).items()
            if isinstance(surface.get("request_body"), dict)
        },
    )


def _geometry_for(route: dict[str, Any]) -> dict[str, Any]:
    """Route-level provider/surface overrides, honouring per-profile geometry."""
    geometry = route.get("geometry")
    if isinstance(geometry, dict):
        return geometry
    return route


async def complete(
    route_id: str,
    *,
    system: str,
    user: str,
    max_tokens: int | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> str:
    """Run one completion through the route's provider and return the text."""
    route = resolve_route(route_id)
    limit = int(max_tokens or route.max_tokens_default)
    if route.provider in _OPENAI_COMPATIBLE_PROVIDERS:
        return await _complete_openai_compatible(
            route, system=system, user=user, max_tokens=limit, http_client=http_client
        )
    if route.provider == "anthropic":
        return await _complete_anthropic(route, system=system, user=user, max_tokens=limit)
    raise ModelRouteError(
        f"Route {route.route_id!r} uses provider {route.provider!r}; no completion path is "
        "implemented for it. Register a supported provider surface instead of hardcoding a client."
    )


async def _complete_openai_compatible(
    route: RouteSurface,
    *,
    system: str,
    user: str,
    max_tokens: int,
    http_client: httpx.AsyncClient | None,
) -> str:
    if not route.base_url:
        raise ModelRouteError(
            f"Route {route.route_id!r} surface {route.surface_name!r} has no base_url"
        )
    api_key = _route_api_key(route)
    body: dict[str, Any] = {
        "model": route.model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        route.token_limit_parameter: max_tokens,
    }
    body.update(route.request_body)
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    url = f"{route.base_url.rstrip('/')}/chat/completions"
    client = http_client or httpx.AsyncClient(timeout=_HTTP_TIMEOUT_SECONDS)
    try:
        response = await client.post(url, json=body, headers=headers)
    except httpx.HTTPError as exc:
        raise ModelRouteError(
            f"Route {route.route_id!r} provider {route.provider!r} model {route.model!r} "
            f"call failed: {exc}"
        ) from exc
    finally:
        if http_client is None:
            await client.aclose()
    if response.status_code >= 400:
        excerpt = response.text[:400].replace("\n", " ")
        raise ModelRouteError(
            f"Route {route.route_id!r} provider {route.provider!r} model {route.model!r} "
            f"returned {response.status_code}: {excerpt}"
        )
    payload = response.json()
    choices = payload.get("choices") or []
    if not choices:
        raise ModelRouteError(
            f"Route {route.route_id!r} returned no choices for model {route.model!r}"
        )
    message = choices[0].get("message") or {}
    return str(message.get("content") or "")


async def _complete_anthropic(
    route: RouteSurface, *, system: str, user: str, max_tokens: int
) -> str:
    api_key = _route_api_key(route)
    try:
        import anthropic
    except ImportError as exc:  # pragma: no cover - dependency is present in the venv
        raise ModelRouteError("anthropic SDK is not installed") from exc
    client = anthropic.AsyncAnthropic(api_key=api_key)
    response = await client.messages.create(
        model=route.model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return response.content[0].text if response.content else ""


def _route_api_key(route: RouteSurface) -> str | None:
    if not route.api_key_env:
        return None
    value = (os.environ.get(route.api_key_env) or "").strip()
    if not value:
        # The scheduled job runs with a bare PATH (no exported provider keys), and
        # the app already keeps its configuration in api/.env. Resolve the route's
        # key name there too, so "which provider" and "where is its key" both come
        # from configuration rather than from a client choice in code.
        value = _dotenv_value(route.api_key_env)
    if not value:
        raise ModelRouteError(
            f"Route {route.route_id!r} needs {route.api_key_env} in the environment or in the "
            "api/.env file, and it is not set in either"
        )
    return value


def _dotenv_value(name: str) -> str:
    """Read one key name from api/.env (never dump or log the file)."""
    for candidate in (Path.cwd() / ".env", Path(__file__).resolve().parents[1] / ".env"):
        try:
            text = candidate.read_text(encoding="utf-8")
        except OSError:
            continue
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, _, raw = stripped.partition("=")
            if key.strip() == name:
                return raw.strip().strip('"').strip("'")
    return ""


@lru_cache(maxsize=1)
def _load_registry() -> dict[str, Any]:
    path = _resolve_registry_path()
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ModelRouteError(f"Failed to parse model route registry {path}: {exc}") from exc
    if not isinstance(raw.get("model_routes"), dict):
        raise ModelRouteError(f"Registry {path} does not define model_routes")
    raw.setdefault("provider_surfaces", {})
    raw["model_routes"] = {
        str(route_id).strip().lower(): route for route_id, route in raw["model_routes"].items()
    }
    return raw


def reset_route_cache() -> None:
    """Drop the cached registry (tests and long-lived callers after a config change)."""
    _load_registry.cache_clear()


def _resolve_registry_path() -> Path:
    configured = os.environ.get(_REGISTRY_ENV_VAR, "").strip()
    if configured:
        candidate = Path(configured).expanduser()
        if candidate.is_file():
            return candidate
        raise ModelRouteError(
            f"{_REGISTRY_ENV_VAR}={configured!r} does not point at a readable file"
        )

    experiments_root = Path(__file__).resolve().parents[3]
    candidates = (
        Path.cwd() / "../../paia-agent-runtime/config/cognition-presets.toml",
        experiments_root / "paia-agent-runtime/config/cognition-presets.toml",
    )
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved.is_file():
            return resolved

    raise ModelRouteError(
        "Unable to locate the Paia model route registry "
        f"(set {_REGISTRY_ENV_VAR} or keep paia-agent-runtime beside training-assistant)"
    )


def _optional_str(value: Any) -> str | None:
    text = str(value or "").strip()
    return text or None
