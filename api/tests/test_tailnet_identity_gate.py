"""The tailnet identity gate: loopback is trusted, anything else needs a login.

Apps 2026-12-10 (Infra's 11-16 listener census): the athlete-health API answered
any tailnet member. The gate refuses a non-loopback caller with no
`Tailscale-User-Login`, refuses a login that is not on the allowlist, and lets
the loopback jobs through untouched — `tailscale serve` injects the header and
strips any the client sent, so the header cannot be forged through the route.
"""

from fastapi.testclient import TestClient

from src.config import settings


def _client(host: str) -> TestClient:
    """A client whose `request.client.host` is the given address.

    `src.main` is imported here rather than at module level: it pulls the coach
    route registry in at import time, and loading it before tests/test_model_routes
    caches a different default for the route those tests resolve.
    """
    from src.main import app

    return TestClient(app, client=(host, 51234))


def test_loopback_is_trusted_without_a_header():
    """The sync jobs, the plan generator and the health probes run on this box."""
    assert _client("127.0.0.1").get("/health").status_code == 200


def test_a_tailnet_caller_with_no_identity_gets_401():
    """A tailnet member who is not Braydon: no header, no data."""
    response = _client("100.68.255.106").get("/health")
    assert response.status_code == 401
    assert "tailnet route" in response.json()["detail"]


def test_an_unlisted_login_gets_401():
    response = _client("100.68.255.106").get(
        "/health", headers={"Tailscale-User-Login": "someone@else.example"}
    )
    assert response.status_code == 401


def test_an_allowed_login_gets_through():
    login = settings.tailnet_allowed_logins[0]
    response = _client("100.68.255.106").get("/health", headers={"Tailscale-User-Login": login})
    assert response.status_code == 200


def test_the_gate_covers_data_routes_too():
    """Health is the cheapest probe; the same wall stands in front of the data."""
    for path in ("/api/athlete", "/api/activities"):
        assert _client("100.68.255.106").get(path).status_code == 401
