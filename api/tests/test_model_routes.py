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

