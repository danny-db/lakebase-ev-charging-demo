"""
Station endpoints.

Provides listing, nearby search (PostGIS), detail view, and status updates
for EV charging stations stored in the `charging.stations` table.
"""

import logging
from fastapi import APIRouter, Query, Request, HTTPException
from fastapi.responses import JSONResponse

from db import get_pool, fetch_all, fetch_one, execute
from models import Station, StationStatus, UserReport, UpdateStatusRequest

logger = logging.getLogger("charge-up")

router = APIRouter(prefix="/api/stations", tags=["stations"])


# ---------------------------------------------------------------------------
# GET /api/stations  --  List stations with optional filters
# ---------------------------------------------------------------------------

@router.get("", response_model=list[Station])
async def list_stations(
    request: Request,
    state: str | None = Query(None, description="Filter by Australian state (e.g. VIC, NSW)"),
    charger_type: str | None = Query(None, description="Filter by charger type (AC or DC)"),
    operator: str | None = Query(None, description="Filter by operator name"),
    limit: int = Query(500, ge=1, le=5000, description="Max rows to return"),
):
    """Return a paginated list of charging stations with optional filters."""
    pool = get_pool(request.app)

    # Build the query dynamically based on which filters are provided
    conditions: list[str] = []
    params: list = []
    idx = 1  # asyncpg uses $1, $2, ... placeholders

    if state:
        conditions.append(f"state = ${idx}")
        params.append(state)
        idx += 1

    if charger_type:
        conditions.append(f"charger_type = ${idx}")
        params.append(charger_type)
        idx += 1

    if operator:
        conditions.append(f"operator ILIKE ${idx}")
        params.append(f"%{operator}%")
        idx += 1

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
        SELECT id, name, address, suburb, state, postcode,
               lat, lng, operator, charger_type, capacity_kw,
               num_connectors, is_free, usage_cost, last_verified
        FROM charging.stations
        {where}
        ORDER BY name
        LIMIT ${idx}
    """
    params.append(limit)

    rows = await fetch_all(pool, query, *params)
    return rows


# ---------------------------------------------------------------------------
# GET /api/stations/nearby  --  PostGIS proximity search
# ---------------------------------------------------------------------------

@router.get("/nearby", response_model=list[Station])
async def nearby_stations(
    request: Request,
    lat: float = Query(..., description="Latitude of the search centre"),
    lng: float = Query(..., description="Longitude of the search centre"),
    radius_km: float = Query(10.0, gt=0, description="Search radius in kilometres"),
    limit: int = Query(20, ge=1, le=200, description="Max rows to return"),
):
    """
    Find stations within *radius_km* of a point using PostGIS.

    Uses ST_DWithin for an indexed distance check and ST_Distance
    to return the exact distance in metres for each result.
    """
    pool = get_pool(request.app)
    radius_m = radius_km * 1000.0

    query = """
        SELECT id, name, address, suburb, state, postcode,
               lat, lng, operator, charger_type, capacity_kw,
               num_connectors, is_free, usage_cost, last_verified,
               ST_Distance(
                   location,
                   ST_SetSRID(ST_MakePoint($1, $2), 4326)::geography
               ) AS distance_m
        FROM charging.stations_geo
        WHERE ST_DWithin(
            location,
            ST_SetSRID(ST_MakePoint($1, $2), 4326)::geography,
            $3
        )
        ORDER BY distance_m
        LIMIT $4
    """

    try:
        rows = await fetch_all(pool, query, lng, lat, radius_m, limit)
        return rows
    except Exception as e:
        logger.error(f"Nearby query failed: {e}")
        return JSONResponse(status_code=500, content={"error": str(e)})


# ---------------------------------------------------------------------------
# GET /api/stations/{station_id}  --  Single station detail
# ---------------------------------------------------------------------------

@router.get("/{station_id}")
async def get_station(request: Request, station_id: int):
    """
    Return a single station together with its current status and all
    user-submitted reports.
    """
    pool = get_pool(request.app)

    # Fetch the station itself
    station = await fetch_one(
        pool,
        """
        SELECT id, name, address, suburb, state, postcode,
               lat, lng, operator, charger_type, capacity_kw,
               num_connectors, is_free, usage_cost, last_verified
        FROM charging.stations
        WHERE id = $1
        """,
        station_id,
    )

    if not station:
        raise HTTPException(status_code=404, detail="Station not found")

    # Fetch current status (may not exist yet)
    status = await fetch_one(
        pool,
        """
        SELECT station_id, status, last_updated, updated_by
        FROM charging.station_status
        WHERE station_id = $1
        """,
        station_id,
    )

    # Fetch related user reports, most recent first
    reports = await fetch_all(
        pool,
        """
        SELECT id, station_id, reporter_name, report_type,
               description, severity, created_at
        FROM charging.user_reports
        WHERE station_id = $1
        ORDER BY created_at DESC
        """,
        station_id,
    )

    return {
        "station": station,
        "status": status,
        "reports": reports,
    }


# ---------------------------------------------------------------------------
# PUT /api/stations/{station_id}/status  --  Upsert station status
# ---------------------------------------------------------------------------

@router.put("/{station_id}/status", response_model=StationStatus)
async def update_status(
    request: Request,
    station_id: int,
    body: UpdateStatusRequest,
):
    """
    Create or update the operational status for a station.

    Uses an INSERT ... ON CONFLICT (upsert) so the first status update
    for a station creates the row, and subsequent ones overwrite it.
    """
    pool = get_pool(request.app)

    # Make sure the station exists first
    station = await fetch_one(
        pool,
        "SELECT id FROM charging.stations WHERE id = $1",
        station_id,
    )
    if not station:
        raise HTTPException(status_code=404, detail="Station not found")

    row = await fetch_one(
        pool,
        """
        INSERT INTO charging.station_status (station_id, status, last_updated, updated_by)
        VALUES ($1, $2, NOW(), $3)
        ON CONFLICT (station_id)
        DO UPDATE SET status      = EXCLUDED.status,
                      last_updated = EXCLUDED.last_updated,
                      updated_by   = EXCLUDED.updated_by
        RETURNING station_id, status, last_updated, updated_by
        """,
        station_id,
        body.status,
        body.updated_by,
    )

    return row
