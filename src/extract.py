"""
extract.py
----------
Handles data extraction from source systems (CSV files, APIs).
In production, replace CSV reads with actual API/DB connectors.
"""

import logging
import pandas as pd
from pathlib import Path
from utils import get_logger

logger = get_logger(__name__)


def extract_orders(source_path: str) -> pd.DataFrame:
    """
    Extract raw orders data from a CSV file.

    Args:
        source_path: Path to the orders CSV file.

    Returns:
        DataFrame with raw orders data.
    """
    logger.info(f"Extracting orders from: {source_path}")
    try:
        df = pd.read_csv(source_path, parse_dates=["order_date", "shipped_date"])
        logger.info(f"Extracted {len(df):,} orders records.")
        return df
    except FileNotFoundError:
        logger.error(f"Source file not found: {source_path}")
        raise


def extract_customers(source_path: str) -> pd.DataFrame:
    """
    Extract raw customers data from a CSV file.

    Args:
        source_path: Path to the customers CSV file.

    Returns:
        DataFrame with raw customers data.
    """
    logger.info(f"Extracting customers from: {source_path}")
    df = pd.read_csv(source_path)
    logger.info(f"Extracted {len(df):,} customer records.")
    return df


def extract_products(source_path: str) -> pd.DataFrame:
    """
    Extract raw products data from a CSV file.

    Args:
        source_path: Path to the products CSV file.

    Returns:
        DataFrame with raw products data.
    """
    logger.info(f"Extracting products from: {source_path}")
    df = pd.read_csv(source_path)
    logger.info(f"Extracted {len(df):,} product records.")
    return df


def validate_schema(df: pd.DataFrame, required_columns: list, table_name: str) -> bool:
    """
    Validate that a DataFrame has all required columns.

    Args:
        df: DataFrame to validate.
        required_columns: List of required column names.
        table_name: Name of the table (for logging).

    Returns:
        True if schema is valid, raises ValueError otherwise.
    """
    missing = set(required_columns) - set(df.columns)
    if missing:
        raise ValueError(f"[{table_name}] Missing required columns: {missing}")
    logger.info(f"[{table_name}] Schema validation passed.")
    return True


# --- Schema definitions ---

ORDERS_REQUIRED_COLUMNS = [
    "order_id", "customer_id", "product_id",
    "order_date", "quantity", "unit_price", "status"
]

CUSTOMERS_REQUIRED_COLUMNS = [
    "customer_id", "first_name", "last_name",
    "email", "country", "signup_date"
]

PRODUCTS_REQUIRED_COLUMNS = [
    "product_id", "product_name", "category",
    "unit_cost", "unit_price"
]


if __name__ == "__main__":
    base = Path(__file__).parent.parent / "data" / "sample"

    orders_df = extract_orders(str(base / "orders.csv"))
    validate_schema(orders_df, ORDERS_REQUIRED_COLUMNS, "orders")

    customers_df = extract_customers(str(base / "customers.csv"))
    validate_schema(customers_df, CUSTOMERS_REQUIRED_COLUMNS, "customers")

    products_df = extract_products(str(base / "products.csv"))
    validate_schema(products_df, PRODUCTS_REQUIRED_COLUMNS, "products")

    print("All extractions completed successfully.")
