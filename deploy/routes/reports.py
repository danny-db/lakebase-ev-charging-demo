"""
Report endpoints.

Allows users to submit and view reports about EV charging stations.
Reports are stored in the Lakebase-only `charging.user_reports` table.
"""

from fastapi import APIRouter, Query, Request, HTTPException

from db import get_pool, fetch_all, fetch_one
from models import UserReport, CreateReportRequest

router = APIRouter(prefix="/api/reports", tags=["reports"])


# ---------------------------------------------------------------------------
# GET /api/reports  --  List recent reports
# ---------------------------------------------------------------------------

@router.get("", response_model=list[dict])
async def list_reports(
    request: Request,
    limit: int = Query(50, ge=1, le=500, description="Max reports to return"),
):
    """
    Return the most recent user reports, joined with the station name
    so the frontend can display a human-readable list.
    """
    pool = get_pool(request.app)

    query = """
        SELECT r.id, r.station_id, r.reporter_name, r.report_type,
               r.description, r.severity, r.created_at,
               s.name AS station_name
        FROM charging.user_reports r
        JOIN charging.stations s ON s.id = r.station_id
        ORDER BY r.created_at DESC
        LIMIT $1
    """

    rows = await fetch_all(pool, query, limit)
    return rows


# ---------------------------------------------------------------------------
# POST /api/reports  --  Create a new report
# ---------------------------------------------------------------------------

@router.post("", response_model=UserReport, status_code=201)
async def create_report(request: Request, body: CreateReportRequest):
    """
    Submit a new report for a charging station.

    Validates that the referenced station exists before inserting.
    """
    pool = get_pool(request.app)

    # Verify the station exists
    station = await fetch_one(
        pool,
        "SELECT id FROM charging.stations WHERE id = $1",
        body.station_id,
    )
    if not station:
        raise HTTPException(status_code=404, detail="Station not found")

    row = await fetch_one(
        pool,
        """
        INSERT INTO charging.user_reports
            (station_id, reporter_name, report_type, description, severity, created_at)
        VALUES ($1, $2, $3, $4, $5, NOW())
        RETURNING id, station_id, reporter_name, report_type,
                  description, severity, created_at
        """,
        body.station_id,
        body.reporter_name,
        body.report_type,
        body.description,
        body.severity,
    )

    return row
