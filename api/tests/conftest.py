"""Suite-wide hygiene: no test inherits another test's loaded route registry.

src.llm caches the loaded registry (lru_cache(maxsize=1) on _load_registry); a test that
points the registry at a tmp path and calls reset_route_cache() leaves that registry cached
for whatever runs next, and in the full suite two model_routes tests read the earlier
file's registry (zai_standard, TEST_ROUTE_KEY) instead of the real one.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest


@pytest.fixture(autouse=True)
def _cold_llm_route_cache() -> Iterator[None]:
    from src import llm

    llm.reset_route_cache()
    try:
        yield
    finally:
        llm.reset_route_cache()
