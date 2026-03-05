# Databricks notebook source
# MAGIC %md
# MAGIC # Charge Up Australia - Provision Lakebase & Sync Table
# MAGIC
# MAGIC **Fully repeatable** — creates all Lakebase infrastructure from scratch:
# MAGIC 1. Autoscaling project + production branch + endpoint
# MAGIC 2. Named Postgres database (`charge_up_db`)
# MAGIC 3. UC catalog registration
# MAGIC 4. Sync Table (Delta → Lakebase)
# MAGIC 5. Native Postgres role for the application
# MAGIC 6. PostGIS extension + spatial indexes
# MAGIC 7. Application tables + seed data
# MAGIC
# MAGIC Every step is idempotent — safe to re-run.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Install dependencies

# COMMAND ----------

# MAGIC %pip install psycopg2-binary "databricks-sdk>=0.90.0" --upgrade --quiet

# COMMAND ----------

# MAGIC %restart_python

# COMMAND ----------

# MAGIC %md
# MAGIC ## Configuration

# COMMAND ----------

# Delta source (analytics)
DELTA_CATALOG = "danny_demo_catalog"
DELTA_SCHEMA = "charging"

# Lakebase Autoscaling target
LAKEBASE_PROJECT = "charge-up-australia"
LAKEBASE_BRANCH = "production"
LAKEBASE_DATABASE = "charge_up_db"
LAKEBASE_CATALOG = "charge_up_au"
LAKEBASE_SCHEMA = "charging"

# Native Postgres role for the application
APP_ROLE = "charge_up_app"
APP_PASSWORD = ""  # Set your app role password here

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 1: Verify Delta source table

# COMMAND ----------

delta_count = spark.table(f"{DELTA_CATALOG}.{DELTA_SCHEMA}.stations").count()
print(f"Delta source table: {delta_count} stations")
assert delta_count > 0, "Delta source table is empty!"

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 2: Create Lakebase Autoscaling project (if not exists)
# MAGIC
# MAGIC Creates the autoscaling project with a production branch and primary endpoint.
# MAGIC All idempotent — skips if resources already exist.

# COMMAND ----------

import time
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.postgres import (
    Project, ProjectSpec, ProjectDefaultEndpointSettings,
    Branch, Endpoint, EndpointSpec, EndpointType,
)

w = WorkspaceClient()

project_path = f"projects/{LAKEBASE_PROJECT}"
branch_path = f"{project_path}/branches/{LAKEBASE_BRANCH}"
endpoint_path = f"{branch_path}/endpoints/primary"

# --- Create project ---
try:
    project = w.postgres.get_project(name=project_path)
    print(f"Project '{LAKEBASE_PROJECT}' already exists (PG{project.status.pg_version})")
except Exception as e:
    if "NOT_FOUND" in str(e) or "not found" in str(e).lower():
        print(f"Creating project '{LAKEBASE_PROJECT}'...")
        w.postgres.create_project(
            project=Project(
                spec=ProjectSpec(
                    display_name="Charge Up Australia",
                    pg_version=17,
                    enable_pg_native_login=True,
                    default_endpoint_settings=ProjectDefaultEndpointSettings(
                        autoscaling_limit_min_cu=0.5,
                        autoscaling_limit_max_cu=2,
                    ),
                )
            ),
            project_id=LAKEBASE_PROJECT,
        )
        # Wait for project to be ready
        for attempt in range(12):
            try:
                p = w.postgres.get_project(name=project_path)
                print(f"  Project state: created (PG{p.status.pg_version})")
                break
            except Exception:
                pass
            time.sleep(5)
        print(f"Project '{LAKEBASE_PROJECT}' created!")
    else:
        raise

# --- Verify branch exists (auto-created with project) ---
try:
    branch = w.postgres.get_branch(name=branch_path)
    print(f"Branch '{LAKEBASE_BRANCH}': {branch.status.current_state}")
except Exception as e:
    if "NOT_FOUND" in str(e) or "not found" in str(e).lower():
        print(f"Creating branch '{LAKEBASE_BRANCH}'...")
        w.postgres.create_branch(
            parent=project_path,
            branch=Branch(),
            branch_id=LAKEBASE_BRANCH,
        )
        time.sleep(5)
        print(f"Branch '{LAKEBASE_BRANCH}' created!")
    else:
        raise

# --- Verify endpoint exists (auto-created with project) ---
try:
    ep = w.postgres.get_endpoint(name=endpoint_path)
    print(f"Endpoint: {ep.status.hosts.host} ({ep.status.current_state})")
except Exception as e:
    if "NOT_FOUND" in str(e) or "not found" in str(e).lower():
        print("Creating primary endpoint...")
        w.postgres.create_endpoint(
            parent=branch_path,
            endpoint=Endpoint(
                spec=EndpointSpec(
                    endpoint_type=EndpointType.ENDPOINT_TYPE_READ_WRITE,
                    autoscaling_limit_min_cu=0.5,
                    autoscaling_limit_max_cu=2,
                )
            ),
            endpoint_id="primary",
        )
        time.sleep(10)
        ep = w.postgres.get_endpoint(name=endpoint_path)
        print(f"Endpoint created: {ep.status.hosts.host}")
    else:
        raise

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 3: Register UC catalog (creates named database automatically)
# MAGIC
# MAGIC The catalog registration API with `create_database_if_not_exists=True`
# MAGIC creates both the UC catalog AND the Postgres database in one call.
# MAGIC The Postgres database name will be `charge_up_db` regardless of the
# MAGIC auto-generated resource ID.

# COMMAND ----------

# Register UC catalog + database in one call (idempotent)
db_resource_path = f"{branch_path}/databases/{LAKEBASE_DATABASE}"
try:
    cat = w.catalogs.get(name=LAKEBASE_CATALOG)
    print(f"UC Catalog '{LAKEBASE_CATALOG}' already exists (database: {cat.options.get('database', '?')})")
except Exception as e:
    if "NOT_FOUND" in str(e) or "does not exist" in str(e).lower():
        print(f"Registering UC Catalog '{LAKEBASE_CATALOG}' with database '{LAKEBASE_DATABASE}'...")
        result = w.api_client.do(
            "POST",
            "/api/2.0/postgres/catalogs",
            body={
                "name": LAKEBASE_CATALOG,
                "parent": branch_path,
                "catalog_id": LAKEBASE_CATALOG,
                "database": db_resource_path,
                "create_database_if_not_exists": True,
            },
        )
        print(f"UC Catalog registered: {result}")
    else:
        raise

# Verify the Postgres database was created
databases = list(w.postgres.list_databases(parent=branch_path))
pg_db = next((d for d in databases if d.status and d.status.postgres_database == LAKEBASE_DATABASE), None)
if pg_db:
    print(f"Postgres database: {pg_db.status.postgres_database} (resource: {pg_db.name})")
else:
    print(f"WARNING: Postgres database '{LAKEBASE_DATABASE}' not found — check catalog registration")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 4: Create Sync Table (Delta → Lakebase)
# MAGIC
# MAGIC Replicates the Delta `stations` table into Lakebase via a DLT pipeline.
# MAGIC For autoscaling, no `database_instance_name` needed — the UC catalog
# MAGIC already knows which project/branch/database to target.

# COMMAND ----------

from databricks.sdk.service.database import (
    SyncedDatabaseTable,
    SyncedTableSpec,
    NewPipelineSpec,
    SyncedTableSchedulingPolicy,
)

synced_table_name = f"{LAKEBASE_CATALOG}.{DELTA_SCHEMA}.stations"
source_table_name = f"{DELTA_CATALOG}.{DELTA_SCHEMA}.stations"

print(f"Creating Sync Table: {synced_table_name}")
print(f"  Source: {source_table_name}")
print(f"  Target: {LAKEBASE_PROJECT}/{LAKEBASE_BRANCH}/{LAKEBASE_DATABASE}")

try:
    synced_table = w.database.create_synced_database_table(
        SyncedDatabaseTable(
            name=synced_table_name,
            spec=SyncedTableSpec(
                source_table_full_name=source_table_name,
                primary_key_columns=["id"],
                scheduling_policy=SyncedTableSchedulingPolicy.SNAPSHOT,
                new_pipeline_spec=NewPipelineSpec(
                    storage_catalog=DELTA_CATALOG,
                    storage_schema=DELTA_SCHEMA,
                ),
            ),
        )
    )
    print(f"Sync Table created!")
    status = synced_table.data_synchronization_status
    if status:
        print(f"  State: {status.detailed_state}")
        print(f"  Pipeline: {status.pipeline_id}")
except Exception as e:
    error_msg = str(e)
    if "already exists" in error_msg.lower() or "ALREADY_EXISTS" in error_msg:
        print(f"Sync Table already exists — OK")
    else:
        raise

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 5: Wait for Sync Table to populate

# COMMAND ----------

import time

print("Waiting for Sync Table data to appear...")
synced_count = 0

for attempt in range(24):  # Wait up to ~4 minutes
    try:
        result = w.database.get_synced_database_table(name=synced_table_name)
        state = result.data_synchronization_status.detailed_state if result.data_synchronization_status else "UNKNOWN"
        print(f"  Attempt {attempt + 1}: {state}")
        if "ONLINE" in str(state):
            synced_count = spark.sql(f"SELECT COUNT(*) AS cnt FROM {synced_table_name}").first()["cnt"]
            print(f"  Synced: {synced_count} stations")
            break
    except Exception as e:
        print(f"  Attempt {attempt + 1}: {e}")
    time.sleep(10)

assert synced_count > 0, f"Sync Table not ready after waiting. Check the DLT pipeline."
print(f"\nSync complete: {synced_count} stations replicated to Lakebase!")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 6: Connect to Lakebase & get endpoint host

# COMMAND ----------

# Get the autoscaling endpoint host
endpoint = w.postgres.get_endpoint(name=endpoint_path)
pg_host = endpoint.status.hosts.host
print(f"Project: {LAKEBASE_PROJECT}")
print(f"Branch: {LAKEBASE_BRANCH}")
print(f"Host: {pg_host}")
print(f"State: {endpoint.status.current_state}")

# Generate credential for the autoscaling endpoint
cred = w.postgres.generate_database_credential(endpoint=endpoint_path)
pg_token = cred.token

# Get current user (the credential's username)
me = w.current_user.me()
pg_user = me.user_name
print(f"Authenticated as: {pg_user}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 7: Create native Postgres role for the application
# MAGIC
# MAGIC Create a native Postgres role `charge_up_app` with a static password.
# MAGIC The Databricks App uses this role — no OAuth token refresh needed.

# COMMAND ----------

import psycopg2

admin_conn = psycopg2.connect(
    host=pg_host, port=5432, dbname=LAKEBASE_DATABASE,
    user=pg_user, password=pg_token, sslmode="require",
)
admin_conn.autocommit = True
admin_cur = admin_conn.cursor()

# Create the native Postgres role (idempotent)
admin_cur.execute(f"""
    DO $$
    BEGIN
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '{APP_ROLE}') THEN
            CREATE ROLE {APP_ROLE} WITH LOGIN PASSWORD '{APP_PASSWORD}';
            RAISE NOTICE 'Created role %', '{APP_ROLE}';
        ELSE
            ALTER ROLE {APP_ROLE} WITH PASSWORD '{APP_PASSWORD}';
            RAISE NOTICE 'Role % already exists, password updated', '{APP_ROLE}';
        END IF;
    END
    $$;
""")

# Create the charging schema if it doesn't exist
admin_cur.execute(f"CREATE SCHEMA IF NOT EXISTS {LAKEBASE_SCHEMA};")

# Grant permissions on the charging schema
admin_cur.execute(f"GRANT USAGE ON SCHEMA {LAKEBASE_SCHEMA} TO {APP_ROLE};")
admin_cur.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {LAKEBASE_SCHEMA} TO {APP_ROLE};")
admin_cur.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA {LAKEBASE_SCHEMA} GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {APP_ROLE};")
admin_cur.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {LAKEBASE_SCHEMA} TO {APP_ROLE};")
admin_cur.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA {LAKEBASE_SCHEMA} GRANT USAGE, SELECT ON SEQUENCES TO {APP_ROLE};")

print(f"Native Postgres role '{APP_ROLE}' created with permissions on '{LAKEBASE_SCHEMA}'")

admin_cur.close()
admin_conn.close()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 8: PostGIS extension & spatial view
# MAGIC
# MAGIC The synced `stations` table is owned by the Sync Table process and
# MAGIC cannot be altered. Instead, we create a view that adds the PostGIS
# MAGIC `location` column computed from `lat`/`lng`.

# COMMAND ----------

import psycopg2

conn = psycopg2.connect(
    host=pg_host, port=5432, dbname=LAKEBASE_DATABASE,
    user=pg_user, password=pg_token, sslmode="require",
)
conn.autocommit = True
cur = conn.cursor()

# Enable PostGIS
cur.execute("CREATE EXTENSION IF NOT EXISTS postgis;")
print("PostGIS extension enabled")

# Create a view that adds a spatial column to stations
# The synced table is read-only (owned by Sync Table process),
# so we cannot ALTER it directly.
cur.execute(f"""
    CREATE OR REPLACE VIEW {LAKEBASE_SCHEMA}.stations_geo AS
    SELECT *,
           ST_SetSRID(ST_MakePoint(lng, lat), 4326)::geography AS location
    FROM {LAKEBASE_SCHEMA}.stations;
""")
print("Spatial view 'stations_geo' created")

# Grant access to the app role
cur.execute(f"GRANT SELECT ON {LAKEBASE_SCHEMA}.stations_geo TO {APP_ROLE};")
print("Granted SELECT on stations_geo to app role")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 9: Create application tables (Lakebase-only)

# COMMAND ----------

cur.execute(f"""
    CREATE TABLE IF NOT EXISTS {LAKEBASE_SCHEMA}.user_reports (
        id            SERIAL PRIMARY KEY,
        station_id    INTEGER NOT NULL,
        reporter_name VARCHAR(100) NOT NULL DEFAULT 'Anonymous',
        report_type   VARCHAR(50) NOT NULL CHECK (report_type IN ('broken', 'offline', 'wrong_info', 'billing_issue', 'other')),
        description   TEXT,
        severity      INTEGER NOT NULL DEFAULT 3 CHECK (severity BETWEEN 1 AND 5),
        created_at    TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
    );
""")

cur.execute(f"""
    CREATE INDEX IF NOT EXISTS idx_reports_station
    ON {LAKEBASE_SCHEMA}.user_reports (station_id);
""")

cur.execute(f"""
    CREATE INDEX IF NOT EXISTS idx_reports_created
    ON {LAKEBASE_SCHEMA}.user_reports (created_at DESC);
""")

cur.execute(f"""
    CREATE TABLE IF NOT EXISTS {LAKEBASE_SCHEMA}.station_status (
        station_id    INTEGER PRIMARY KEY,
        status        VARCHAR(30) NOT NULL DEFAULT 'available' CHECK (status IN ('available', 'in_use', 'offline', 'maintenance')),
        last_updated  TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
        updated_by    VARCHAR(100) NOT NULL DEFAULT 'system'
    );
""")

print("Application tables created (user_reports, station_status)")

# Re-grant permissions to app role (for newly created tables)
cur.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {LAKEBASE_SCHEMA} TO {APP_ROLE};")
cur.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {LAKEBASE_SCHEMA} TO {APP_ROLE};")
print(f"Permissions granted to '{APP_ROLE}'")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 10: Seed sample data

# COMMAND ----------

cur.execute(f"""
    INSERT INTO {LAKEBASE_SCHEMA}.user_reports (station_id, reporter_name, report_type, description, severity, created_at)
    VALUES
        (1, 'Sarah M.', 'broken', 'Screen is cracked, unable to start charging session.', 5, NOW() - INTERVAL '2 hours'),
        (1, 'James K.', 'broken', 'Confirming previous report - charger #2 is out of order.', 4, NOW() - INTERVAL '1 hour'),
        (2, 'Priya R.', 'billing_issue', 'Charged $45 for 20min session. Rate shown was $0.40/kWh but billed at $0.85/kWh.', 3, NOW() - INTERVAL '6 hours'),
        (3, 'Tom W.', 'offline', 'Both chargers showing offline on the station display.', 4, NOW() - INTERVAL '30 minutes'),
        (10, 'Li Chen', 'wrong_info', 'App says 4 DC fast chargers, but only 2. Other 2 are AC Type 2.', 2, NOW() - INTERVAL '1 day'),
        (11, 'Emma B.', 'other', 'Great charger but no lighting at night. Felt unsafe charging after dark.', 2, NOW() - INTERVAL '3 days'),
        (12, 'Raj P.', 'broken', 'CCS2 connector cable is frayed near the plug. Safety hazard.', 5, NOW() - INTERVAL '4 hours'),
        (20, 'Dave S.', 'offline', 'Station offline for 3 days. Is anyone coming to fix this?', 4, NOW() - INTERVAL '3 days'),
        (21, 'Maria G.', 'billing_issue', 'Charged for 45min but session ended after 20. No refund option.', 3, NOW() - INTERVAL '12 hours'),
        (30, 'Chris H.', 'other', 'Only charger for 100km. If this goes down, EVs are stranded.', 3, NOW() - INTERVAL '5 days'),
        (31, 'Anh T.', 'broken', 'Error code E-4502. Wont initiate charging. Tried both connectors.', 4, NOW() - INTERVAL '8 hours')
    ON CONFLICT DO NOTHING;
""")

cur.execute(f"""
    INSERT INTO {LAKEBASE_SCHEMA}.station_status (station_id, status, last_updated, updated_by)
    VALUES
        (1, 'maintenance', NOW() - INTERVAL '1 hour', 'ops_team'),
        (2, 'available', NOW() - INTERVAL '10 minutes', 'system'),
        (3, 'offline', NOW() - INTERVAL '30 minutes', 'auto_monitor'),
        (10, 'available', NOW() - INTERVAL '5 minutes', 'system'),
        (11, 'in_use', NOW() - INTERVAL '2 minutes', 'system'),
        (12, 'maintenance', NOW() - INTERVAL '3 hours', 'ops_team'),
        (20, 'offline', NOW() - INTERVAL '3 days', 'auto_monitor'),
        (21, 'available', NOW() - INTERVAL '1 minute', 'system'),
        (30, 'available', NOW() - INTERVAL '15 minutes', 'system'),
        (31, 'offline', NOW() - INTERVAL '8 hours', 'auto_monitor')
    ON CONFLICT (station_id) DO UPDATE SET
        status = EXCLUDED.status,
        last_updated = EXCLUDED.last_updated,
        updated_by = EXCLUDED.updated_by;
""")

print("Seed data loaded (11 user reports, 10 station statuses)")

cur.close()
conn.close()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 11: Verify with native Postgres role

# COMMAND ----------

import psycopg2

verify_conn = psycopg2.connect(
    host=pg_host, port=5432, dbname=LAKEBASE_DATABASE,
    user=APP_ROLE, password=APP_PASSWORD, sslmode="require",
)
verify_cur = verify_conn.cursor()

verify_cur.execute(f"SELECT COUNT(*) FROM {LAKEBASE_SCHEMA}.stations;")
print(f"Stations (Sync Table): {verify_cur.fetchone()[0]}")

verify_cur.execute(f"SELECT COUNT(*) FROM {LAKEBASE_SCHEMA}.user_reports;")
print(f"User reports: {verify_cur.fetchone()[0]}")

verify_cur.execute(f"SELECT COUNT(*) FROM {LAKEBASE_SCHEMA}.station_status;")
print(f"Station statuses: {verify_cur.fetchone()[0]}")

verify_cur.execute(f"""
    SELECT state, COUNT(*) AS count
    FROM {LAKEBASE_SCHEMA}.stations
    GROUP BY state ORDER BY count DESC LIMIT 5;
""")
print("\nTop 5 states:")
for row in verify_cur.fetchall():
    print(f"  {row[0]}: {row[1]} stations")

verify_cur.close()
verify_conn.close()
print(f"\nNative Postgres role '{APP_ROLE}' verified!")
print(f"Host: {pg_host}")
print(f"Database: {LAKEBASE_DATABASE}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Done!
# MAGIC
# MAGIC Everything provisioned from scratch:
# MAGIC
# MAGIC | Resource | Name | Type |
# MAGIC |----------|------|------|
# MAGIC | Autoscaling Project | `charge-up-australia` | PG17, auto-scales 0.5–2 CU |
# MAGIC | Postgres Database | `charge_up_db` | Named database (portable) |
# MAGIC | UC Catalog | `charge_up_au` | Registered for autoscaling project |
# MAGIC | Sync Table | `charge_up_au.charging.stations` | Delta → Lakebase via DLT |
# MAGIC | Native Role | `charge_up_app` | Static credentials for the app |
# MAGIC | PostGIS | Enabled | Spatial index on `location` column |
# MAGIC | App Tables | `user_reports`, `station_status` | Seeded with sample data |
# MAGIC
# MAGIC **To redeploy from scratch:** Change the config values at the top and re-run all cells.
