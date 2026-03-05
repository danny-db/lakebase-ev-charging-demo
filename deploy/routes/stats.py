"""
Stats endpoint.

Provides aggregated dashboard statistics in a single API call so the
React frontend can render summary cards without multiple round-trips.
"""

from fastapi import APIRouter, Request

from db import get_pool, fetch_all, fetch_one
from models import StatsResponse

router = APIRouter(prefix="/api/stats", tags=["stats"])


# ---------------------------------------------------------------------------
# GET /api/stats  --  Dashboard aggregates
# ---------------------------------------------------------------------------

@router.get("", response_model=StatsResponse)
async def get_stats(request: Request):
    """
    Return a snapshot of key metrics:
    - Total number of stations
    - Station count broken down by state
    - Station count broken down by charger type (AC / DC)
    - Total number of open user reports
    - The 5 most recent user reports
    """
    pool = get_pool(request.app)

    # Total stations
    total_row = await fetch_one(
        pool,
        "SELECT COUNT(*)::int AS total FROM charging.stations",
    )
    total_stations = total_row["total"] if total_row else 0

    # Stations grouped by state
    state_rows = await fetch_all(
        pool,
        """
        SELECT state, COUNT(*)::int AS count
        FROM charging.stations
        GROUP BY state
        ORDER BY count DESC
        """,
    )
    by_state = {row["state"]: row["count"] for row in state_rows}

    # Stations grouped by charger type
    type_rows = await fetch_all(
        pool,
        """
        SELECT charger_type, COUNT(*)::int AS count
        FROM charging.stations
        GROUP BY charger_type
        ORDER BY count DESC
        """,
    )
    by_charger_type = {row["charger_type"]: row["count"] for row in type_rows}

    # Total reports
    report_total_row = await fetch_one(
        pool,
        "SELECT COUNT(*)::int AS total FROM charging.user_reports",
    )
    total_reports = report_total_row["total"] if report_total_row else 0

    # 5 most recent reports
    recent_reports = await fetch_all(
        pool,
        """
        SELECT id, station_id, reporter_name, report_type,
               description, severity, created_at
        FROM charging.user_reports
        ORDER BY created_at DESC
        LIMIT 5
        """,
    )

    return StatsResponse(
        total_stations=total_stations,
        by_state=by_state,
        by_charger_type=by_charger_type,
        total_reports=total_reports,
        recent_reports=recent_reports,
    )
