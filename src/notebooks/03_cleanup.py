# Databricks notebook source
# MAGIC %md
# MAGIC # Charge Up Australia - Cleanup All Resources
# MAGIC
# MAGIC **Tears down everything** created by notebooks 01 and 02:
# MAGIC 1. Sync Table (DLT pipeline)
# MAGIC 2. UC Catalog (Lakebase-linked)
# MAGIC 3. Named Postgres database
# MAGIC 4. Lakebase Autoscaling project (endpoint, branch, project)
# MAGIC 5. Delta tables in Unity Catalog
# MAGIC
# MAGIC Every step is idempotent — safe to re-run even if some resources are already gone.
# MAGIC
# MAGIC **WARNING**: This is destructive. All data will be lost.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Install dependencies

# COMMAND ----------

# MAGIC %pip install "databricks-sdk>=0.90.0" --upgrade --quiet

# COMMAND ----------

# MAGIC %restart_python

# COMMAND ----------

# MAGIC %md
# MAGIC ## Configuration
# MAGIC
# MAGIC Must match the values used in notebooks 01 and 02.

# COMMAND ----------

# Delta source (analytics)
DELTA_CATALOG = "danny_demo_catalog"
DELTA_SCHEMA = "charging"

# Lakebase Autoscaling target
LAKEBASE_PROJECT = "charge-up-australia"
LAKEBASE_BRANCH = "production"
LAKEBASE_DATABASE = "charge_up_db"
LAKEBASE_CATALOG = "charge_up_au"

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 1: Delete Sync Table

# COMMAND ----------

from databricks.sdk import WorkspaceClient

w = WorkspaceClient()

synced_table_name = f"{LAKEBASE_CATALOG}.{DELTA_SCHEMA}.stations"

try:
    w.database.delete_synced_database_table(name=synced_table_name)
    print(f"Sync Table '{synced_table_name}' deleted")
except Exception as e:
    if "NOT_FOUND" in str(e) or "not found" in str(e).lower() or "does not exist" in str(e).lower():
        print(f"Sync Table '{synced_table_name}' not found — already deleted")
    else:
        print(f"Warning deleting Sync Table: {e}")

# Also clean up DLT pipeline if it exists
try:
    pipelines = w.pipelines.list_pipelines(filter=f"name LIKE '%{LAKEBASE_CATALOG}%'")
    for p in pipelines:
        print(f"Deleting DLT pipeline: {p.name} ({p.pipeline_id})")
        w.pipelines.delete(pipeline_id=p.pipeline_id)
        print(f"  Deleted")
except Exception as e:
    print(f"Note: {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 2: Delete UC Catalog (Lakebase-linked)

# COMMAND ----------

# Postgres-managed catalogs (CATALOG_MANAGED_POSTGRESQL) must be deleted
# via the Postgres API, not the standard catalogs API.
try:
    w.api_client.do("DELETE", f"/api/2.0/postgres/catalogs/{LAKEBASE_CATALOG}")
    print(f"UC Catalog '{LAKEBASE_CATALOG}' deleted (via postgres API)")
except Exception as e:
    if "NOT_FOUND" in str(e) or "not found" in str(e).lower() or "does not exist" in str(e).lower():
        print(f"UC Catalog '{LAKEBASE_CATALOG}' not found — already deleted")
    else:
        # Fallback: try standard catalogs API (in case type changed)
        try:
            w.catalogs.delete(name=LAKEBASE_CATALOG, force=True)
            print(f"UC Catalog '{LAKEBASE_CATALOG}' deleted (via catalogs API)")
        except Exception as e2:
            print(f"Warning deleting catalog: {e2}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 3: Delete Postgres databases
# MAGIC
# MAGIC The database resource ID may be auto-generated (e.g. `db-xxxx-yyyy`),
# MAGIC so we find databases by matching the Postgres database name.

# COMMAND ----------

project_path = f"projects/{LAKEBASE_PROJECT}"
branch_path = f"{project_path}/branches/{LAKEBASE_BRANCH}"

try:
    databases = list(w.postgres.list_databases(parent=branch_path))
    for db in databases:
        pg_name = db.status.postgres_database if db.status else "?"
        print(f"Deleting database: {db.name} (postgres: {pg_name})")
        try:
            w.postgres.delete_database(name=db.name)
            print(f"  Deleted")
        except Exception as del_err:
            print(f"  Warning: {del_err}")
    if not databases:
        print("No databases found — already deleted")
except Exception as e:
    if "NOT_FOUND" in str(e) or "not found" in str(e).lower():
        print(f"Branch not found — databases already deleted")
    else:
        print(f"Warning listing databases: {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 4: Delete Lakebase Autoscaling project
# MAGIC
# MAGIC Deletes the entire project (cascades endpoint + branch).
# MAGIC Cannot delete primary endpoint or root branch individually —
# MAGIC must delete the project. After database deletion there is a
# MAGIC reconciliation period, so we retry with backoff.

# COMMAND ----------

import time

# Delete the project with retries (endpoint reconciliation may still be in progress)
max_attempts = 6
for attempt in range(1, max_attempts + 1):
    try:
        w.postgres.delete_project(name=project_path)
        print(f"Project '{LAKEBASE_PROJECT}' deleted")
        break
    except Exception as e:
        err_msg = str(e)
        if "NOT_FOUND" in err_msg or "not found" in err_msg.lower():
            print(f"Project '{LAKEBASE_PROJECT}' not found — already deleted")
            break
        elif "reconciliation" in err_msg.lower() and attempt < max_attempts:
            wait = 15 * attempt
            print(f"  Attempt {attempt}: endpoint reconciling, waiting {wait}s...")
            time.sleep(wait)
        else:
            print(f"Warning deleting project: {e}")
            break

print("\nLakebase Autoscaling project cleanup complete!")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 5: Delete Delta tables in Unity Catalog

# COMMAND ----------

tables_to_drop = ["stations"]

for table_name in tables_to_drop:
    full_name = f"{DELTA_CATALOG}.{DELTA_SCHEMA}.{table_name}"
    try:
        spark.sql(f"DROP TABLE IF EXISTS {full_name}")
        print(f"Dropped Delta table: {full_name}")
    except Exception as e:
        print(f"Warning dropping {full_name}: {e}")

# Drop the schema (only if empty)
try:
    spark.sql(f"DROP SCHEMA IF EXISTS {DELTA_CATALOG}.{DELTA_SCHEMA}")
    print(f"Dropped schema: {DELTA_CATALOG}.{DELTA_SCHEMA}")
except Exception as e:
    print(f"Note: Schema not dropped (may have other tables): {e}")

print("\nDelta tables cleaned up!")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Done!
# MAGIC
# MAGIC All resources have been removed:
# MAGIC
# MAGIC | Resource | Status |
# MAGIC |----------|--------|
# MAGIC | Sync Table | Deleted |
# MAGIC | DLT Pipeline | Deleted |
# MAGIC | UC Catalog (`charge_up_au`) | Deleted |
# MAGIC | Postgres Database (`charge_up_db`) | Deleted |
# MAGIC | Lakebase Project (`charge-up-australia`) | Deleted |
# MAGIC | Delta Tables | Dropped |
# MAGIC
# MAGIC **To recreate everything:** Run notebooks 01 and 02 in order.
