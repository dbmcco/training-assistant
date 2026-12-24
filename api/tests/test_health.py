import pytest
from httpx import ASGITransport, AsyncClient

import src.main as main_mod

app = main_mod.app


@pytest.mark.asyncio
async def test_health():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_health_ready_ok(monkeypatch):
    async def _db_ready() -> bool:
        return True

    monkeypatch.setattr(main_mod, "check_db_ready", _db_ready)
    app.state.startup_warmup = {"ok": True, "error": None, "duration_ms": 1.0}

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.get("/health/ready")

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["db_ok"] is True
    assert body["warmup_ok"] is True


@pytest.mark.asyncio
async def test_health_ready_degraded_when_db_unavailable(monkeypatch):
    async def _db_not_ready() -> bool:
        return False

    monkeypatch.setattr(main_mod, "check_db_ready", _db_not_ready)
    app.state.startup_warmup = {"ok": True, "error": None, "duration_ms": 1.0}

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.get("/health/ready")

    assert resp.status_code == 503
    assert resp.json()["detail"]["status"] == "degraded"


@pytest.mark.asyncio
async def test_warm_startup_records_a_failed_warmup_instead_of_raising(monkeypatch):
    # The one broad handler in core (warm_startup_queries) exists so a cold or slow DB
    # cannot stop the app from booting. Its contract: the failure is recorded and
    # surfaced by /health/ready - never swallowed, never raised. The wg task
    # drift-harden-run-specdrift-coredrift asked whether this guard hides anything;
    # this test is the answer, pinned (2026-12-24).

    class _ColdPool:
        def __init__(self, *_args, **_kwargs):
            pass

        async def __aenter__(self):
            raise RuntimeError("pool is cold")

        async def __aexit__(self, *_exc):
            return False

    monkeypatch.setattr(main_mod, "async_session", _ColdPool)

    await main_mod.warm_startup_queries()  # must not raise

    warm = main_mod.app.state.startup_warmup
    assert warm["ok"] is False
    assert warm["error"] == "RuntimeError: pool is cold"
    assert isinstance(warm["duration_ms"], (int, float))


@pytest.mark.asyncio
async def test_warm_startup_records_ok_when_the_queries_run(monkeypatch):
    class _Db:
        async def execute(self, _stmt):
            return None

    class _Session:
        def __init__(self, *_args, **_kwargs):
            pass

        async def __aenter__(self):
            return _Db()

        async def __aexit__(self, *_exc):
            return False

    monkeypatch.setattr(main_mod, "async_session", _Session)

    await main_mod.warm_startup_queries()

    warm = main_mod.app.state.startup_warmup
    assert warm["ok"] is True
    assert warm["error"] is None
    assert isinstance(warm["duration_ms"], (int, float))
