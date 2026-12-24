import pytest
from sqlalchemy import func, select, text

from src.db.connection import async_session
from src.db.models import GarminActivity, GarminDailySummary


@pytest.mark.asyncio
async def test_can_read_garmin_activities():
    async with async_session() as session:
        result = await session.execute(
            select(func.count()).select_from(GarminActivity)
        )
        count = result.scalar()
    assert count > 0, "Expected existing garmin_activities rows"


@pytest.mark.asyncio
async def test_can_read_garmin_daily_summary():
    async with async_session() as session:
        result = await session.execute(
            select(func.count()).select_from(GarminDailySummary)
        )
        count = result.scalar()
    assert count > 0, "Expected existing garmin_daily_summary rows"

@pytest.mark.asyncio
async def test_alert_log_id_has_a_database_default():
    # The morning alert writer failed in July because alert_log.id had no database
    # default (wg repair-alert-log). Every other table's id defaults to gen_random_uuid()
    # in the database; this one must too, so a raw insert can never fail on it.
    async with async_session() as session:
        default = (
            await session.execute(
                text(
                    "select column_default from information_schema.columns "
                    "where table_name = 'alert_log' and column_name = 'id'"
                )
            )
        ).scalar()
    assert default is not None, "alert_log.id has no database default"
