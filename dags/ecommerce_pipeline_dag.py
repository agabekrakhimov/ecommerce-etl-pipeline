"""
ecommerce_pipeline_dag.py
--------------------------
Airflow DAG for the E-Commerce ETL pipeline.

Schedule: Daily at 6:00 AM UTC
Flow:
    1. Extract: Pull raw data from source CSVs (or API in production)
    2. Validate: Fail the task on schema, null, duplicate, or range errors
    3. Load:    Load raw data into PostgreSQL raw schema
    4. Transform: Run dbt models (staging → marts)
    5. Test:    Run dbt tests to validate data quality
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
from airflow.utils.dates import days_ago
import sys
import os

# Add src to path so we can import pipeline modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

# --- Default args ---
default_args = {
    "owner": "ogabek",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

# --- DAG definition ---
with DAG(
    dag_id="ecommerce_pipeline",
    default_args=default_args,
    description="Daily E-Commerce ETL: Extract → Validate → Load → dbt Transform → dbt Test",
    schedule_interval="0 6 * * *",   # Every day at 06:00 UTC
    start_date=days_ago(1),
    catchup=False,
    tags=["ecommerce", "etl", "dbt"],
) as dag:

    # ──────────────────────────────────────────────────
    # TASK 1: Extract orders
    # ──────────────────────────────────────────────────
    def _extract_orders(**context):
        from extract import extract_orders
        from quality import validate_orders
        data_path = "/opt/airflow/data/sample/orders.csv"
        df = validate_orders(extract_orders(data_path))
        context["ti"].xcom_push(key="orders_count", value=len(df))
        print(f"Extracted {len(df):,} orders.")

    extract_orders_task = PythonOperator(
        task_id="extract_orders",
        python_callable=_extract_orders,
    )

    # ──────────────────────────────────────────────────
    # TASK 2: Extract customers
    # ──────────────────────────────────────────────────
    def _extract_customers(**context):
        from extract import extract_customers
        from quality import validate_customers
        data_path = "/opt/airflow/data/sample/customers.csv"
        df = validate_customers(extract_customers(data_path))
        context["ti"].xcom_push(key="customers_count", value=len(df))
        print(f"Extracted {len(df):,} customers.")

    extract_customers_task = PythonOperator(
        task_id="extract_customers",
        python_callable=_extract_customers,
    )

    # ──────────────────────────────────────────────────
    # TASK 3: Extract products
    # ──────────────────────────────────────────────────
    def _extract_products(**context):
        from extract import extract_products
        from quality import validate_products
        data_path = "/opt/airflow/data/sample/products.csv"
        df = validate_products(extract_products(data_path))
        context["ti"].xcom_push(key="products_count", value=len(df))
        print(f"Extracted {len(df):,} products.")

    extract_products_task = PythonOperator(
        task_id="extract_products",
        python_callable=_extract_products,
    )

    # ──────────────────────────────────────────────────
    # TASK 4: Load all raw data to PostgreSQL
    # ──────────────────────────────────────────────────
    def _load_raw(**context):
        import pandas as pd
        from load import get_db_engine, ensure_schema_exists, load_to_raw
        from quality import validate_customers, validate_orders, validate_products

        engine = get_db_engine()
        ensure_schema_exists(engine, "raw")

        tables = {
            "orders": ("/opt/airflow/data/sample/orders.csv", validate_orders),
            "customers": ("/opt/airflow/data/sample/customers.csv", validate_customers),
            "products": ("/opt/airflow/data/sample/products.csv", validate_products),
        }

        total_rows = 0
        for table, (path, validate) in tables.items():
            df = validate(pd.read_csv(path))
            rows = load_to_raw(df, table, engine, schema="raw", if_exists="replace")
            total_rows += rows

        print(f"Total rows loaded: {total_rows:,}")

    load_raw_task = PythonOperator(
        task_id="load_raw",
        python_callable=_load_raw,
    )

    # ──────────────────────────────────────────────────
    # TASK 5: Run dbt models (staging → marts)
    # ──────────────────────────────────────────────────
    dbt_run_task = BashOperator(
        task_id="dbt_run",
        bash_command="cd /opt/airflow/dbt && dbt run --profiles-dir .",
    )

    # ──────────────────────────────────────────────────
    # TASK 6: Run dbt tests
    # ──────────────────────────────────────────────────
    dbt_test_task = BashOperator(
        task_id="dbt_test",
        bash_command="cd /opt/airflow/dbt && dbt test --profiles-dir .",
    )

    # ──────────────────────────────────────────────────
    # DAG dependency graph
    # ──────────────────────────────────────────────────
    [extract_orders_task, extract_customers_task, extract_products_task] >> load_raw_task >> dbt_run_task >> dbt_test_task
