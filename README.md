# Charge Up Australia — End-to-End Lakebase Demo

An EV charging network platform built entirely on Databricks, demonstrating how **Lakebase** (managed PostgreSQL) bridges the lakehouse and application serving layers.

## What This Demo Shows

This is a complete, working application that uses every layer of the Databricks platform:

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Data Ingestion** | Databricks Notebooks | Load ~3,000 Australian EV charger stations from OpenChargeMap |
| **Analytics Store** | Unity Catalog + Delta | Analytical queries on station data |
| **Serving Layer** | Lakebase (Autoscaling) | Low-latency Postgres for the application |
| **Data Bridge** | Sync Table | Zero-pipeline replication from Delta to Lakebase |
| **Backend API** | FastAPI + asyncpg | REST API with PostGIS spatial queries |
| **Frontend** | React + Vite + Leaflet | Interactive map with station details and user reports |
| **Geospatial** | PostGIS on Lakebase | Proximity search, spatial indexing |
| **Dashboard** | AI/BI (Lakeview) | Operational dashboard with live Lakebase data |
| **Deployment** | Databricks Asset Bundles | Infrastructure-as-code, single command deploy |

## Architecture

```
                         DATABRICKS PLATFORM
    ┌──────────────────────────────────────────────────────────┐
    │                                                          │
    │  ┌──────────────┐    Sync Table    ┌──────────────────┐  │
    │  │  Unity Catalog│ ──────────────► │    LAKEBASE      │  │
    │  │  Delta Tables │                 │   (Postgres)     │  │
    │  │              │                  │                  │  │
    │  │  - stations  │                  │  - stations      │  │
    │  │              │                  │  - user_reports  │  │
    │  │              │                  │  - station_status│  │
    │  └──────┬───────┘                  └───────┬──────────┘  │
    │         │                                  │             │
    │         │ query                    connect  │             │
    │         ▼                                  ▼             │
    │  ┌──────────────┐                  ┌──────────────────┐  │
    │  │  DBSQL /     │◄── UC catalog ─► │  DATABRICKS APP  │  │
    │  │  AI/BI       │                  │                  │  │
    │  │  Dashboard   │                  │  FastAPI backend │  │
    │  │              │                  │  + React frontend│  │
    │  └──────────────┘                  │  + PostGIS maps  │  │
    │                                    └──────────────────┘  │
    │                                                          │
    │  ALL deployed via Databricks Asset Bundles (DABs)        │
    └──────────────────────────────────────────────────────────┘
```

### Data Flow

```
OpenChargeMap API
  → Notebook ingests into Unity Catalog Delta table
    → Sync Table replicates to Lakebase (analytics → serving)
      → FastAPI reads from Lakebase (low-latency serving)
        → React app shows map + station details
          → User submits a report → FastAPI writes to Lakebase
            → DBSQL queries Lakebase via UC catalog
              → AI/BI dashboard shows operational + user data
```

Data flows in **both directions**. Analytics data serves applications (Sync Table). Application data feeds back into analytics (UC catalog). One platform.

## The Scenario

**"Charge Up Australia"** — Inspired by the [Australian Government's Charge Up EV Charging Grants](https://www.dcceew.gov.au/energy/transport/charge-up) program, this platform demonstrates how a charging network operator might:

- **Analyse** station coverage across Australia (lakehouse analytics)
- **Serve** real-time station data to a consumer app (Lakebase)
- **Accept** user reports and status updates (CRUD on Lakebase)
- **Monitor** network health (AI/BI dashboard on live Lakebase data)
- **Find** nearby stations using spatial queries (PostGIS on Lakebase)

## Project Structure

```
├── databricks.yml                        # DABs bundle configuration
├── resources/
│   └── app.yaml                          # Databricks App configuration
├── src/
│   ├── notebooks/
│   │   ├── 01_ingest_stations.py         # Fetch + load stations into Delta
│   │   ├── 02_verify_sync.py             # Lakebase project, Sync Table, PostGIS, app tables
│   │   └── 03_cleanup.py                 # Tear down all resources
│   ├── backend/
│   │   ├── app.py                        # FastAPI application
│   │   ├── db.py                         # asyncpg connection pool
│   │   ├── models.py                     # Pydantic models
│   │   └── routes/
│   │       ├── stations.py               # Station CRUD + PostGIS nearby search
│   │       ├── reports.py                # User report submission
│   │       └── stats.py                  # Aggregated statistics
│   ├── frontend/
│   │   ├── src/
│   │   │   ├── App.tsx                   # Main app component
│   │   │   ├── components/
│   │   │   │   ├── Map.tsx               # Leaflet map with station pins
│   │   │   │   ├── StationPanel.tsx      # Station detail + report form
│   │   │   │   └── FilterBar.tsx         # State / charger type filters
│   │   │   └── api/client.ts             # API client
│   │   ├── package.json
│   │   └── vite.config.ts
│   ├── dashboard/
│   │   └── charging_network.lvdash.json  # AI/BI Lakeview dashboard
│   └── lakebase/
│       ├── setup.sql                     # PostGIS + app table DDL
│       └── seed.sql                      # Sample user reports
└── deploy/                               # Production-ready app bundle
    ├── app.py, db.py, models.py
    ├── routes/
    └── static/                           # Built React frontend
```

## Prerequisites

- Databricks workspace with **Lakebase** enabled
- Databricks CLI v0.229.0+ (`databricks auth login`)
- Python 3.11+
- Node.js 18+ (for frontend development)
- An [OpenChargeMap API key](https://openchargemap.org/site/develop/api) (free)

## Quick Start

### 1. Configure

Edit the notebook configuration variables in `src/notebooks/01_ingest_stations.py` and `src/notebooks/02_verify_sync.py`:

```python
CATALOG = "your_catalog"
SCHEMA = "charging"
```

Set your OpenChargeMap API key in `src/notebooks/01_ingest_stations.py`.

Set your app role password in `src/notebooks/02_verify_sync.py`.

Update `resources/app.yaml` with your Lakebase endpoint host and credentials.

### 2. Deploy

```bash
# Validate the bundle
databricks bundle validate -p <your-profile>

# Deploy everything (notebooks, jobs, dashboard, app config)
databricks bundle deploy -p <your-profile>
```

### 3. Run the Data Pipeline

```bash
# Step 1: Ingest station data into Delta
databricks bundle run ingest_ev_stations -p <your-profile>

# Step 2: Create Lakebase project, Sync Table, PostGIS, app tables
databricks bundle run setup_lakebase -p <your-profile>
```

### 4. Deploy the App

The Databricks App serves the FastAPI backend + React frontend from `deploy/`.

### 5. Clean Up

```bash
# Tear down all Lakebase resources, Sync Table, and Delta tables
databricks bundle run cleanup_resources -p <your-profile>
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/stations` | List stations with optional filters (state, charger_type, operator) |
| `GET` | `/api/stations/nearby?lat=&lng=&radius_km=` | PostGIS proximity search |
| `GET` | `/api/stations/{id}` | Station detail with status and reports |
| `PUT` | `/api/stations/{id}/status` | Update station operational status |
| `POST` | `/api/reports` | Submit a user report (broken charger, wrong info) |
| `GET` | `/api/stats` | Aggregated network statistics |

### PostGIS Example

```sql
SELECT name, address, charger_type,
       ST_Distance(location, ST_SetSRID(ST_MakePoint(151.21, -33.87), 4326)::geography) AS distance_m
FROM charging.stations_geo
WHERE ST_DWithin(location, ST_SetSRID(ST_MakePoint(151.21, -33.87), 4326)::geography, 10000)
ORDER BY distance_m
LIMIT 10;
```

Find the 10 nearest chargers within 10km of Sydney CBD. Sub-millisecond on Lakebase.

## Dataset

- **Source:** [OpenChargeMap](https://openchargemap.org/) (Open Database License)
- **Coverage:** ~3,000 public EV charging stations across Australia
- **States:** NSW, VIC, QLD, SA, WA, TAS, NT, ACT
- **Charger types:** AC (7-22kW) and DC fast chargers (50-350kW)
- **Operators:** Chargefox, Evie Networks, Tesla, NRMA, and more

## Key Concepts Demonstrated

- **Sync Table** — Zero-infrastructure replication from Delta Lake to Lakebase
- **Lakebase Autoscaling** — Managed PostgreSQL with scale-to-zero
- **PostGIS on Lakebase** — Spatial queries at application speed inside Databricks
- **Bidirectional data flow** — Analytics feeds apps (Sync Table), apps feed analytics (UC catalog)
- **Databricks Apps** — Full-stack web application hosted on Databricks
- **AI/BI Dashboards** — Operational dashboards querying both Delta and Lakebase
- **DABs** — Entire stack defined as code, deployed with one command

## License

This project is provided as a demo/reference implementation. The EV charging station data is sourced from [OpenChargeMap](https://openchargemap.org/) under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/).
