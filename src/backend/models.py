"""
Pydantic models for request/response validation.

These models mirror the Lakebase (Postgres) tables in the `charging` schema
and provide type-safe serialisation for the FastAPI endpoints.
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Station
# ---------------------------------------------------------------------------

class Station(BaseModel):
    """A single EV charging station."""

    id: int
    name: str
    address: str
    suburb: str
    state: str
    postcode: str
    lat: float
    lng: float
    operator: str
    charger_type: str  # "AC" or "DC"
    capacity_kw: float
    num_connectors: int
    is_free: bool
    usage_cost: Optional[str] = None
    last_verified: Optional[datetime] = None

    # Only populated by the /nearby endpoint
    distance_m: Optional[float] = None


# ---------------------------------------------------------------------------
# Station Status
# ---------------------------------------------------------------------------

class StationStatus(BaseModel):
    """Current operational status of a station."""

    station_id: int
    status: str
    last_updated: Optional[datetime] = None
    updated_by: Optional[str] = None


class UpdateStatusRequest(BaseModel):
    """Body for PUT /api/stations/{id}/status."""

    status: str = Field(..., max_length=30)
    updated_by: str = Field(..., max_length=100)


# ---------------------------------------------------------------------------
# User Reports
# ---------------------------------------------------------------------------

class UserReport(BaseModel):
    """A user-submitted report about a station."""

    id: int
    station_id: int
    reporter_name: str
    report_type: str
    description: Optional[str] = None
    severity: int = Field(..., ge=1, le=5)
    created_at: Optional[datetime] = None


class CreateReportRequest(BaseModel):
    """Body for POST /api/reports."""

    station_id: int
    reporter_name: str = Field(..., max_length=100)
    report_type: str = Field(..., max_length=50)
    description: Optional[str] = None
    severity: int = Field(..., ge=1, le=5)


# ---------------------------------------------------------------------------
# Dashboard Statistics
# ---------------------------------------------------------------------------

class StatsResponse(BaseModel):
    """Aggregated statistics shown on the dashboard."""

    total_stations: int
    by_state: dict[str, int]
    by_charger_type: dict[str, int]
    total_reports: int
    recent_reports: list[UserReport]


# ---------------------------------------------------------------------------
# Nearby Query (used as query-param documentation)
# ---------------------------------------------------------------------------

class NearbyQuery(BaseModel):
    """Parameters for the nearby-stations search."""

    lat: float
    lng: float
    radius_km: float = Field(default=10.0, gt=0)
