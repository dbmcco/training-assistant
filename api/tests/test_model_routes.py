from src.config import Settings
from src.model_routes import TRAINING_ASSISTANT_COACH_ROUTE, default_coach_model, model_for_route


def test_training_assistant_coach_route_resolves_from_the_registry():
    # The registry is the authority for which model serves the coach route. This
    # used to pin "claude-sonnet-4-6" and had been failing on main since the route
    # moved to z.ai glm-5.3 — a stale pin, not a code contract.
    assert TRAINING_ASSISTANT_COACH_ROUTE == "training_assistant.coach"
    resolved = model_for_route(TRAINING_ASSISTANT_COACH_ROUTE)
    assert resolved
    assert default_coach_model() == resolved


def test_settings_coach_model_default_resolves_from_registry():
    settings = Settings(_env_file=None)

    assert settings.coach_model == default_coach_model()


def test_settings_coach_model_override_still_wins():
    settings = Settings(coach_model="custom-coach-model")

    assert settings.coach_model == "custom-coach-model"



def test_coach_route_rides_the_local_model_gateway_not_zai_direct():
    # 2026-11-14: the Monday 04:00 weekly plan job died because this route named
    # api.z.ai directly and that key was revoked on 10-28. The job now goes through
    # the local model gateway's lunaroute passthrough, so a plan can be generated
    # without any direct provider key and personal training data leaves the box
    # only through our own gateway.
    from src.llm import resolve_route

    route = resolve_route(TRAINING_ASSISTANT_COACH_ROUTE)

    assert route.surface_name == "lunaroute"
    assert route.provider == "lunaroute"
    assert route.model == "glm-5.3"
    assert route.base_url == "http://127.0.0.1:8792/p/lunaroute/v1"
    assert "api.z.ai" not in (route.base_url or "")


def test_settings_accept_the_gateway_credential_the_coach_route_names(monkeypatch):
    # Settings forbids unknown keys, so an api/.env line for the route's credential
    # crashed every entry point (pydantic extra_forbidden) before this was declared.
    # plan_generate resolves that credential by name from the same .env, so the
    # name has to be a settings field even though the route loader reads it directly.
    from src.llm import resolve_route

    credential_name = resolve_route(TRAINING_ASSISTANT_COACH_ROUTE).api_key_env
    assert credential_name

    monkeypatch.setenv(credential_name, "test-only-value")
    settings = Settings(_env_file=None)

    assert getattr(settings, credential_name.lower(), None) == "test-only-value"


def test_the_route_cache_is_cold_at_every_test_start():
    """A test that loads another registry (test_llm_route_provider.py points the registry at a
    tmp path and resets the cache) must not leave it warm for the next test: the full suite
    failed two of these tests on the registry the earlier file loaded. Every test starts cold."""
    from src import llm

    assert llm._load_registry.cache_info().currsize == 0
