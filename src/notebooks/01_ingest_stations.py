# Databricks notebook source
# MAGIC %md
# MAGIC # Charge Up Australia - Data Ingestion
# MAGIC
# MAGIC Load Australian EV charging station data from OpenChargeMap into Unity Catalog.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Install dependencies

# COMMAND ----------

# MAGIC %pip install requests

# COMMAND ----------

# MAGIC %md
# MAGIC ## Configuration

# COMMAND ----------

CATALOG = "danny_demo_catalog"
SCHEMA = "charging"
TABLE = "stations"

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 1: Fetch data from OpenChargeMap API

# COMMAND ----------

import requests
import json

API_URL = "https://api.openchargemap.io/v3/poi/"
params = {
    "output": "json",
    "countrycode": "AU",
    "maxresults": 5000,
    "compact": True,
    "verbose": False,
    "key": "",  # Set your OpenChargeMap API key here (get one at https://openchargemap.org/site/develop/api)
}

print("Fetching Australian EV charging stations from OpenChargeMap...")
response = requests.get(API_URL, params=params)
response.raise_for_status()
raw_data = response.json()
print(f"Fetched {len(raw_data)} stations")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 2: Parse and clean the data

# COMMAND ----------

from pyspark.sql import Row
from pyspark.sql.types import (
    StructType,
    StructField,
    IntegerType,
    StringType,
    DoubleType,
    BooleanType,
    TimestampType,
)
from datetime import datetime

CHARGER_TYPE_MAP = {
    # ConnectionTypeID -> friendly name
    1: "Type 1 (AC)",
    2: "Type 2 (AC)",
    25: "Type 2 (AC)",
    30: "CCS (DC)",
    32: "CCS2 (DC)",
    33: "CCS2 (DC)",
    27: "Tesla Supercharger (DC)",
    0: "Unknown",
}


def classify_charger(connections):
    """Classify a station as AC or DC based on its highest-power connector."""
    if not connections:
        return "AC", 0.0, 0
    max_kw = 0.0
    has_dc = False
    count = len(connections)
    for conn in connections:
        kw = conn.get("PowerKW") or 0
        if kw > max_kw:
            max_kw = kw
        type_id = conn.get("ConnectionTypeID") or 0
        if type_id in (30, 32, 33, 27):
            has_dc = True
    charger_type = "DC" if has_dc or max_kw >= 50 else "AC"
    return charger_type, max_kw, count


def parse_station(raw):
    """Parse a single OpenChargeMap POI into a clean row."""
    addr = raw.get("AddressInfo") or {}
    operator_info = raw.get("OperatorInfo") or {}
    connections = raw.get("Connections") or []
    status_type = raw.get("StatusType") or {}
    usage_type = raw.get("UsageType") or {}

    charger_type, capacity_kw, num_connectors = classify_charger(connections)

    lat = addr.get("Latitude")
    lng = addr.get("Longitude")
    if lat is None or lng is None:
        return None

    state_or_province = addr.get("StateOrProvince") or ""
    state = state_or_province.strip().upper()
    # Normalise common Australian state abbreviations
    state_map = {
        "NEW SOUTH WALES": "NSW",
        "VICTORIA": "VIC",
        "QUEENSLAND": "QLD",
        "SOUTH AUSTRALIA": "SA",
        "WESTERN AUSTRALIA": "WA",
        "TASMANIA": "TAS",
        "NORTHERN TERRITORY": "NT",
        "AUSTRALIAN CAPITAL TERRITORY": "ACT",
    }
    state = state_map.get(state, state)

    is_free = False
    usage_cost = raw.get("UsageCost") or ""
    if usage_type.get("IsPayAtLocation") is False or "free" in usage_cost.lower():
        is_free = True

    date_last_verified = raw.get("DateLastVerified")
    last_verified = None
    if date_last_verified:
        try:
            last_verified = datetime.fromisoformat(
                date_last_verified.replace("Z", "+00:00")
            )
        except (ValueError, TypeError):
            pass

    return Row(
        id=int(raw.get("ID", 0)),
        name=(addr.get("Title") or "Unknown Station").strip(),
        address=(addr.get("AddressLine1") or "").strip(),
        suburb=(addr.get("Town") or "").strip(),
        state=state,
        postcode=(addr.get("Postcode") or "").strip(),
        lat=float(lat),
        lng=float(lng),
        operator=(operator_info.get("Title") or "Unknown").strip(),
        charger_type=charger_type,
        capacity_kw=float(capacity_kw) if capacity_kw else 0.0,
        num_connectors=int(num_connectors),
        is_free=is_free,
        usage_cost=usage_cost.strip() if usage_cost else "",
        last_verified=last_verified,
    )


rows = [r for r in (parse_station(s) for s in raw_data) if r is not None]
print(f"Parsed {len(rows)} valid stations")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 3: Create Delta table in Unity Catalog

# COMMAND ----------

schema = StructType(
    [
        StructField("id", IntegerType(), False),
        StructField("name", StringType(), False),
        StructField("address", StringType(), True),
        StructField("suburb", StringType(), True),
        StructField("state", StringType(), True),
        StructField("postcode", StringType(), True),
        StructField("lat", DoubleType(), False),
        StructField("lng", DoubleType(), False),
        StructField("operator", StringType(), True),
        StructField("charger_type", StringType(), True),
        StructField("capacity_kw", DoubleType(), True),
        StructField("num_connectors", IntegerType(), True),
        StructField("is_free", BooleanType(), True),
        StructField("usage_cost", StringType(), True),
        StructField("last_verified", TimestampType(), True),
    ]
)

df = spark.createDataFrame(rows, schema)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 3b: Filter to valid Australian states only

# COMMAND ----------

VALID_STATES = ["NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT"]
before_count = df.count()
df = df.filter(df.state.isin(VALID_STATES))
after_count = df.count()
print(f"Filtered {before_count} → {after_count} stations (kept only {', '.join(VALID_STATES)})")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 4: Write to Unity Catalog

# COMMAND ----------

# spark.sql(f"CREATE CATALOG IF NOT EXISTS {CATALOG}")  # Catalog already exists
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{SCHEMA}")

# Check if table already has data (workaround for metastore IAM permission issues)
table_name = f"{CATALOG}.{SCHEMA}.{TABLE}"
try:
    existing_count = spark.table(table_name).count()
    if existing_count > 0:
        print(f"Table {table_name} already has {existing_count} stations — skipping write")
        print("(Delete the table manually if you need to refresh the data)")
    else:
        raise Exception("Table exists but is empty")
except Exception:
    try:
        df.write.mode("overwrite").saveAsTable(table_name)
        count = spark.table(table_name).count()
        print(f"Wrote {count} stations to {table_name}")
    except Exception as e:
        if "UNAUTHORIZED_ACCESS" in str(e) or "PERMISSION_DENIED" in str(e):
            print(f"WARNING: Cannot write to {table_name} due to storage permissions.")
            print("The metastore IAM role may not be configured for this catalog.")
            print(f"Fetched {len(rows)} stations from API — data is ready in the DataFrame.")
            print("Data will be loaded directly into Lakebase in notebook 02.")
            # Register as a temp view so downstream cells can still explore the data
            df.createOrReplaceTempView("stations_staging")
        else:
            raise

# COMMAND ----------

# MAGIC %md
# MAGIC ## Quick Exploration

# COMMAND ----------

# Use the Delta table if it exists, otherwise fall back to the staging temp view
try:
    explore_df = spark.table(f"{CATALOG}.{SCHEMA}.{TABLE}")
except Exception:
    explore_df = spark.table("stations_staging")
explore_df.createOrReplaceTempView("stations_explore")

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT state, COUNT(*) AS station_count
# MAGIC FROM stations_explore
# MAGIC GROUP BY state
# MAGIC ORDER BY station_count DESC

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT charger_type, COUNT(*) AS count,
# MAGIC        ROUND(AVG(capacity_kw), 1) AS avg_capacity_kw
# MAGIC FROM stations_explore
# MAGIC GROUP BY charger_type

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT operator, COUNT(*) AS station_count
# MAGIC FROM stations_explore
# MAGIC GROUP BY operator
# MAGIC ORDER BY station_count DESC
# MAGIC LIMIT 10
