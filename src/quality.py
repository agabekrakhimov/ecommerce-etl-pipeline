"""
quality.py
----------
Data quality checks for extracted e-commerce batches.

The dbt staging models drop null keys, non-positive amounts, and bad emails.
These checks fail the task instead, so a bad extract never lands in the raw
schema. Airflow runs them after extract and again before load.
"""

import pandas as pd

from extract import (
    CUSTOMERS_REQUIRED_COLUMNS,
    ORDERS_REQUIRED_COLUMNS,
    PRODUCTS_REQUIRED_COLUMNS,
    validate_schema,
)
from utils import get_logger

logger = get_logger(__name__)

# One row per order line. order_id alone is not the grain.
ORDERS_KEY = ["order_id", "product_id"]
CUSTOMERS_KEY = ["customer_id"]
PRODUCTS_KEY = ["product_id"]

# Same bounds the staging models already assume.
ORDERS_RANGES = [
    {"column": "quantity", "gt": 0},
    {"column": "unit_price", "gt": 0},
]
PRODUCTS_RANGES = [
    {"column": "unit_price", "gt": 0},
    {"column": "unit_cost", "gte": 0},
]


class DataQualityError(ValueError):
    """Raised when a dataset fails one or more data quality checks."""

    def __init__(self, table_name: str, failures: list[str]):
        self.table_name = table_name
        self.failures = list(failures)
        details = "\n".join(f"- {failure}" for failure in self.failures)
        super().__init__(
            f"[{table_name}] data quality check failed "
            f"({len(self.failures)} issue(s)):\n{details}"
        )


def _fail(table_name: str, failures: list[str]) -> None:
    raise DataQualityError(table_name, failures)


def _raise(table_name: str, failures: list[str]) -> None:
    error = DataQualityError(table_name, failures)
    logger.error(str(error))
    raise error


def _missing_mask(series: pd.Series) -> pd.Series:
    """True for NA values and blank strings."""
    missing = series.isna()
    if series.dtype == object or pd.api.types.is_string_dtype(series):
        stripped = series.astype("string").str.strip()
        missing = missing | stripped.isna() | stripped.eq("")
    return missing


def _range_label(rule: dict) -> str:
    parts = []
    if "gt" in rule:
        parts.append(f"> {rule['gt']}")
    if "gte" in rule:
        parts.append(f">= {rule['gte']}")
    if "lt" in rule:
        parts.append(f"< {rule['lt']}")
    if "lte" in rule:
        parts.append(f"<= {rule['lte']}")
    return " and ".join(parts) if parts else "any"


def _as_utc_day(today) -> pd.Timestamp:
    """Return a naive UTC midnight for `today` (or now, when today is omitted)."""
    if today is None:
        stamp = pd.Timestamp.now(tz="UTC")
    else:
        stamp = pd.Timestamp(today)
        if stamp.tzinfo is None:
            stamp = stamp.tz_localize("UTC")
        else:
            stamp = stamp.tz_convert("UTC")
    return stamp.tz_convert(None).normalize()


def _coerce_dates(series: pd.Series) -> pd.Series:
    parsed = pd.to_datetime(series, errors="coerce", utc=False)
    if getattr(parsed.dt, "tz", None) is not None:
        parsed = parsed.dt.tz_convert("UTC").dt.tz_convert(None)
    return parsed


def check_schema(df: pd.DataFrame, required_columns: list, table_name: str) -> None:
    """Fail when required columns are absent."""
    try:
        validate_schema(df, required_columns, table_name)
    except ValueError as exc:
        detail = str(exc)
        prefix = f"[{table_name}] "
        if detail.startswith(prefix):
            detail = detail[len(prefix):]
        _raise(table_name, [f"schema: {detail}"])


def check_not_null(df: pd.DataFrame, columns: list, table_name: str) -> None:
    """Fail when any required value is null or blank."""
    problems = []
    for column in columns:
        if column not in df.columns:
            problems.append(f"null: {column}: column missing")
            continue
        missing = _missing_mask(df[column])
        count = int(missing.sum())
        if count:
            problems.append(f"null: {column}: {count} null or blank value(s)")
    if problems:
        _fail(table_name, problems)
    logger.info(f"[{table_name}] Null check passed for {list(columns)}.")


def check_unique(df: pd.DataFrame, columns: list, table_name: str) -> None:
    """Fail when the key columns are duplicated."""
    missing_cols = [column for column in columns if column not in df.columns]
    if missing_cols:
        _fail(table_name, [f"duplicate: missing key columns {missing_cols}"])
    if df.empty:
        logger.info(f"[{table_name}] Duplicate check passed on {list(columns)}.")
        return

    duplicated = df.duplicated(subset=list(columns), keep=False)
    count = int(duplicated.sum())
    if count:
        examples = (
            df.loc[duplicated, list(columns)]
            .drop_duplicates()
            .head(3)
            .to_dict(orient="records")
        )
        _fail(
            table_name,
            [
                f"duplicate: {count} row(s) share key {list(columns)} "
                f"(examples: {examples})"
            ],
        )
    logger.info(f"[{table_name}] Duplicate check passed on {list(columns)}.")


def check_ranges(df: pd.DataFrame, rules: list, table_name: str) -> None:
    """Fail when numeric columns fall outside an allowed range."""
    comparisons = (
        ("gt", lambda series, bound: series <= bound),
        ("gte", lambda series, bound: series < bound),
        ("lt", lambda series, bound: series >= bound),
        ("lte", lambda series, bound: series > bound),
    )
    problems = []
    for rule in rules:
        column = rule["column"]
        if column not in df.columns:
            problems.append(f"range: {column}: column missing")
            continue

        series = df[column]
        numeric = pd.to_numeric(series, errors="coerce")
        present = ~_missing_mask(series)
        non_numeric = present & numeric.isna()
        if non_numeric.any():
            examples = series.loc[non_numeric].head(3).tolist()
            problems.append(
                f"range: {column}: {int(non_numeric.sum())} non-numeric value(s) "
                f"(examples: {examples})"
            )

        outside = pd.Series(False, index=df.index)
        for operator, compare in comparisons:
            if operator in rule:
                outside = outside | compare(numeric, rule[operator])
        outside = outside & numeric.notna()
        if outside.any():
            examples = series.loc[outside].head(3).tolist()
            problems.append(
                f"range: {column}: {int(outside.sum())} value(s) outside "
                f"{_range_label(rule)} (examples: {examples})"
            )

    if problems:
        _fail(table_name, problems)
    logger.info(f"[{table_name}] Range check passed.")


def check_order_dates(df: pd.DataFrame, table_name: str = "orders", today=None) -> None:
    """Fail on unparseable, future, or impossible order dates.

    shipped_date may be null (not shipped yet). When it is present it must
    fall on or after order_date, which is what fct_orders.days_to_ship assumes.
    """
    problems = []
    if "order_date" not in df.columns:
        _fail(table_name, ["range: order_date: column missing"])

    today_day = _as_utc_day(today)
    order_dates = _coerce_dates(df["order_date"])
    present = ~_missing_mask(df["order_date"])
    unparseable = present & order_dates.isna()
    if unparseable.any():
        problems.append(
            f"range: order_date: {int(unparseable.sum())} unparseable value(s)"
        )

    future = order_dates.notna() & (order_dates.dt.normalize() > today_day)
    if future.any():
        problems.append(
            f"range: order_date: {int(future.sum())} value(s) after {today_day.date()}"
        )

    if "shipped_date" in df.columns:
        shipped = _coerce_dates(df["shipped_date"])
        shipped_present = ~_missing_mask(df["shipped_date"])
        bad_shipped = shipped_present & shipped.isna()
        if bad_shipped.any():
            problems.append(
                f"range: shipped_date: {int(bad_shipped.sum())} unparseable value(s)"
            )
        too_early = (
            shipped.notna()
            & order_dates.notna()
            & (shipped.dt.normalize() < order_dates.dt.normalize())
        )
        if too_early.any():
            problems.append(
                f"range: shipped_date: {int(too_early.sum())} value(s) before order_date"
            )

    if problems:
        _fail(table_name, problems)
    logger.info(f"[{table_name}] Order date check passed.")


def check_signup_dates(df: pd.DataFrame, table_name: str = "customers", today=None) -> None:
    """Fail when signup_date is unparseable or in the future."""
    if "signup_date" not in df.columns:
        _fail(table_name, ["range: signup_date: column missing"])

    today_day = _as_utc_day(today)
    signup = _coerce_dates(df["signup_date"])
    present = ~_missing_mask(df["signup_date"])
    problems = []
    unparseable = present & signup.isna()
    if unparseable.any():
        problems.append(
            f"range: signup_date: {int(unparseable.sum())} unparseable value(s)"
        )
    future = signup.notna() & (signup.dt.normalize() > today_day)
    if future.any():
        problems.append(
            f"range: signup_date: {int(future.sum())} value(s) after {today_day.date()}"
        )
    if problems:
        _fail(table_name, problems)
    logger.info(f"[{table_name}] Signup date check passed.")


def check_email(df: pd.DataFrame, table_name: str = "customers", column: str = "email") -> None:
    """Fail when a present email has no '@', matching stg_customers."""
    if column not in df.columns:
        _fail(table_name, [f"schema: {column}: column missing"])

    present = ~_missing_mask(df[column])
    emails = df.loc[present, column].astype("string").str.strip()
    invalid = ~emails.str.contains("@", regex=False, na=False)
    count = int(invalid.sum())
    if count:
        examples = emails.loc[invalid].head(3).tolist()
        _fail(
            table_name,
            [f"schema: {column}: {count} value(s) missing '@' (examples: {examples})"],
        )
    logger.info(f"[{table_name}] Email check passed.")


def _run(table_name: str, checks: list) -> None:
    """Run checks and raise once with every failure."""
    failures = []
    for check in checks:
        try:
            check()
        except DataQualityError as exc:
            failures.extend(exc.failures)
    if failures:
        _raise(table_name, failures)


def validate_orders(df: pd.DataFrame, today=None) -> pd.DataFrame:
    """Run schema, null, duplicate, and range checks for orders.

    Returns the same DataFrame when every check passes.
    """
    check_schema(df, ORDERS_REQUIRED_COLUMNS, "orders")
    _run(
        "orders",
        [
            lambda: check_not_null(df, ORDERS_REQUIRED_COLUMNS, "orders"),
            lambda: check_unique(df, ORDERS_KEY, "orders"),
            lambda: check_ranges(df, ORDERS_RANGES, "orders"),
            lambda: check_order_dates(df, "orders", today=today),
        ],
    )
    logger.info(f"[orders] Data quality checks passed ({len(df):,} rows).")
    return df


def validate_customers(df: pd.DataFrame, today=None) -> pd.DataFrame:
    """Run schema, null, duplicate, and range checks for customers."""
    check_schema(df, CUSTOMERS_REQUIRED_COLUMNS, "customers")
    _run(
        "customers",
        [
            lambda: check_not_null(df, CUSTOMERS_REQUIRED_COLUMNS, "customers"),
            lambda: check_unique(df, CUSTOMERS_KEY, "customers"),
            lambda: check_signup_dates(df, "customers", today=today),
            lambda: check_email(df, "customers"),
        ],
    )
    logger.info(f"[customers] Data quality checks passed ({len(df):,} rows).")
    return df


def validate_products(df: pd.DataFrame) -> pd.DataFrame:
    """Run schema, null, duplicate, and range checks for products."""
    check_schema(df, PRODUCTS_REQUIRED_COLUMNS, "products")
    _run(
        "products",
        [
            lambda: check_not_null(df, PRODUCTS_REQUIRED_COLUMNS, "products"),
            lambda: check_unique(df, PRODUCTS_KEY, "products"),
            lambda: check_ranges(df, PRODUCTS_RANGES, "products"),
        ],
    )
    logger.info(f"[products] Data quality checks passed ({len(df):,} rows).")
    return df
