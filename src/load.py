"""
load.py
-------
Handles loading cleaned DataFrames into PostgreSQL (raw schema).
dbt handles subsequent transformations from raw → staging → marts.
"""

import os
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from utils import get_logger

logger = get_logger(__name__)


def get_db_engine() -> Engine:
    """
    Create a SQLAlchemy engine from environment variables.

    Returns:
        SQLAlchemy Engine connected to PostgreSQL.
    """
    host = os.getenv("POSTGRES_HOST", "localhost")
    port = os.getenv("POSTGRES_PORT", "5432")
    db = os.getenv("POSTGRES_DB", "ecommerce_dw")
    user = os.getenv("POSTGRES_USER", "dw_user")
    password = os.getenv("POSTGRES_PASSWORD", "dw_password")

    conn_str = f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db}"
    engine = create_engine(conn_str, pool_pre_ping=True)
    logger.info(f"Database engine created for: {host}:{port}/{db}")
    return engine


def load_to_raw(
    df: pd.DataFrame,
    table_name: str,
    engine: Engine,
    schema: str = "raw",
    if_exists: str = "append"
) -> int:
    """
    Load a DataFrame into the raw schema in PostgreSQL.

    Args:
        df: DataFrame to load.
        table_name: Target table name.
        engine: SQLAlchemy engine.
        schema: Target schema (default: 'raw').
        if_exists: Action if table exists ('append', 'replace', 'fail').

    Returns:
        Number of rows loaded.
    """
    logger.info(f"Loading {len(df):,} rows into {schema}.{table_name} ...")

    # Add ingestion metadata
    df = df.copy()
    df["_ingested_at"] = pd.Timestamp.utcnow()
    df["_source"] = "csv_extract"

    df.to_sql(
        name=table_name,
        con=engine,
        schema=schema,
        if_exists=if_exists,
        index=False,
        chunksize=1000,
        method="multi"
    )

    logger.info(f"Successfully loaded {len(df):,} rows into {schema}.{table_name}.")
    return len(df)


def ensure_schema_exists(engine: Engine, schema: str = "raw") -> None:
    """
    Create schema if it does not already exist.

    Args:
        engine: SQLAlchemy engine.
        schema: Schema name to create.
    """
    with engine.connect() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))
        conn.commit()
    logger.info(f"Schema '{schema}' is ready.")


def truncate_table(engine: Engine, table_name: str, schema: str = "raw") -> None:
    """
    Truncate a table before a full reload.

    Args:
        engine: SQLAlchemy engine.
        table_name: Table to truncate.
        schema: Schema containing the table.
    """
    with engine.connect() as conn:
        conn.execute(text(f"TRUNCATE TABLE {schema}.{table_name}"))
        conn.commit()
    logger.info(f"Truncated {schema}.{table_name}.")


if __name__ == "__main__":
    import pandas as pd
    from pathlib import Path

    engine = get_db_engine()
    ensure_schema_exists(engine, "raw")

    base = Path(__file__).parent.parent / "data" / "sample"

    tables = {
        "orders": "orders.csv",
        "customers": "customers.csv",
        "products": "products.csv",
    }

    for table, filename in tables.items():
        df = pd.read_csv(base / filename)
        load_to_raw(df, table, engine, schema="raw", if_exists="replace")

    print("All tables loaded into raw schema.")
