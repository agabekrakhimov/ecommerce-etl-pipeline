"""
test_quality.py
---------------
Unit tests for the data quality checks in src/quality.py.
Run with: pytest tests/ -v
"""

import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from quality import (
    DataQualityError,
    check_email,
    check_not_null,
    check_ranges,
    check_unique,
    validate_customers,
    validate_orders,
    validate_products,
)

TODAY = "2024-06-01"


def orders_frame(rows=None, **overrides) -> pd.DataFrame:
    base = {
        "order_id": "o1",
        "customer_id": "c1",
        "product_id": "p1",
        "order_date": "2024-05-10",
        "shipped_date": "2024-05-12",
        "quantity": 2,
        "unit_price": 19.5,
        "status": "shipped",
    }
    if rows is None:
        base.update(overrides)
        rows = [base]
    return pd.DataFrame(rows)


def customers_frame(rows=None, **overrides) -> pd.DataFrame:
    base = {
        "customer_id": "c1",
        "first_name": "Ada",
        "last_name": "Lovelace",
        "email": "ada@example.com",
        "country": "UK",
        "signup_date": "2023-01-15",
    }
    if rows is None:
        base.update(overrides)
        rows = [base]
    return pd.DataFrame(rows)


def products_frame(rows=None, **overrides) -> pd.DataFrame:
    base = {
        "product_id": "p1",
        "product_name": "Notebook",
        "category": "stationery",
        "unit_cost": 4.0,
        "unit_price": 9.0,
    }
    if rows is None:
        base.update(overrides)
        rows = [base]
    return pd.DataFrame(rows)


class TestOrdersQuality:
    def test_valid_orders_pass_and_are_not_copied(self):
        df = orders_frame()
        original = df.copy(deep=True)
        result = validate_orders(df, today=TODAY)
        assert result is df
        pd.testing.assert_frame_equal(df, original)

    def test_same_order_different_products_are_allowed(self):
        df = orders_frame(
            rows=[
                {
                    "order_id": "o1",
                    "customer_id": "c1",
                    "product_id": "p1",
                    "order_date": "2024-05-10",
                    "shipped_date": "2024-05-10",
                    "quantity": 1,
                    "unit_price": "10.00",
                    "status": "shipped",
                },
                {
                    "order_id": "o1",
                    "customer_id": "c1",
                    "product_id": "p2",
                    "order_date": "2024-05-10",
                    "shipped_date": None,
                    "quantity": "2",
                    "unit_price": 5,
                    "status": "pending",
                },
            ]
        )
        validate_orders(df, today=TODAY)

    def test_empty_frame_with_columns_passes(self):
        df = pd.DataFrame(columns=list(orders_frame().columns))
        validate_orders(df, today=TODAY)

    def test_missing_column_raises(self):
        df = orders_frame().drop(columns=["unit_price"])
        with pytest.raises(DataQualityError, match="schema: Missing required columns") as exc:
            validate_orders(df, today=TODAY)
        assert "unit_price" in str(exc.value)
        assert isinstance(exc.value, ValueError)

    def test_null_and_blank_keys_raise(self):
        df = orders_frame(
            rows=[
                {
                    "order_id": None,
                    "customer_id": "  ",
                    "product_id": "p1",
                    "order_date": "2024-05-10",
                    "quantity": 1,
                    "unit_price": 10,
                    "status": "shipped",
                }
            ]
        )
        with pytest.raises(DataQualityError, match="null: order_id") as exc:
            validate_orders(df, today=TODAY)
        message = str(exc.value)
        assert "null: customer_id" in message
        assert "1 null or blank value(s)" in message

    def test_duplicate_order_line_raises(self):
        row = orders_frame().iloc[0].to_dict()
        df = orders_frame(rows=[row, dict(row)])
        with pytest.raises(DataQualityError, match="duplicate:") as exc:
            validate_orders(df, today=TODAY)
        assert "['order_id', 'product_id']" in str(exc.value)
        assert "2 row(s)" in str(exc.value)

    def test_non_positive_quantity_and_price_raise(self):
        df = orders_frame(quantity=0, unit_price=-1)
        with pytest.raises(DataQualityError, match=r"range: quantity: 1 value\(s\) outside > 0") as exc:
            validate_orders(df, today=TODAY)
        assert "range: unit_price: 1 value(s) outside > 0" in str(exc.value)

    def test_non_numeric_quantity_raises(self):
        df = orders_frame(quantity="many")
        with pytest.raises(DataQualityError, match="range: quantity: 1 non-numeric"):
            validate_orders(df, today=TODAY)

    def test_future_order_date_raises(self):
        df = orders_frame(order_date="2024-06-02", shipped_date=None)
        with pytest.raises(DataQualityError, match="range: order_date: 1 value\\(s\\) after 2024-06-01"):
            validate_orders(df, today=TODAY)

    def test_order_date_on_today_passes(self):
        validate_orders(orders_frame(order_date=TODAY, shipped_date=TODAY), today=TODAY)

    def test_shipped_before_order_raises(self):
        df = orders_frame(order_date="2024-05-10", shipped_date="2024-05-09")
        with pytest.raises(DataQualityError, match="shipped_date: 1 value\\(s\\) before order_date"):
            validate_orders(df, today=TODAY)

    def test_unparseable_dates_raise(self):
        df = orders_frame(order_date="yesterday", shipped_date="soon")
        with pytest.raises(DataQualityError, match="order_date: 1 unparseable") as exc:
            validate_orders(df, today=TODAY)
        assert "shipped_date: 1 unparseable" in str(exc.value)

    def test_null_and_range_failures_are_reported_together(self):
        df = orders_frame(customer_id=None, quantity=-3)
        with pytest.raises(DataQualityError) as exc:
            validate_orders(df, today=TODAY)
        message = str(exc.value)
        assert "null: customer_id" in message
        assert "range: quantity" in message
        assert "2 issue(s)" in message

    def test_default_today_accepts_a_past_order(self):
        validate_orders(orders_frame(order_date="2020-01-01", shipped_date="2020-01-02"))


class TestCustomersQuality:
    def test_valid_customers_pass(self):
        df = customers_frame()
        assert validate_customers(df, today=TODAY) is df

    def test_duplicate_customer_raises(self):
        row = customers_frame().iloc[0].to_dict()
        other = dict(row)
        other["email"] = "ada.other@example.com"
        df = customers_frame(rows=[row, other])
        with pytest.raises(DataQualityError, match="duplicate:") as exc:
            validate_customers(df, today=TODAY)
        assert "customer_id" in str(exc.value)

    def test_blank_email_raises(self):
        df = customers_frame(email="   ")
        with pytest.raises(DataQualityError, match="null: email"):
            validate_customers(df, today=TODAY)

    def test_email_without_at_raises(self):
        df = customers_frame(email="ada.example.com")
        with pytest.raises(DataQualityError, match="schema: email: 1 value\\(s\\) missing '@'"):
            validate_customers(df, today=TODAY)

    def test_future_signup_raises(self):
        df = customers_frame(signup_date="2024-07-01")
        with pytest.raises(DataQualityError, match="range: signup_date: 1 value\\(s\\) after 2024-06-01"):
            validate_customers(df, today=TODAY)

    def test_signup_on_today_passes(self):
        validate_customers(customers_frame(signup_date=TODAY), today=TODAY)

    def test_unparseable_signup_raises(self):
        df = customers_frame(signup_date="not-a-date")
        with pytest.raises(DataQualityError, match="signup_date: 1 unparseable"):
            validate_customers(df, today=TODAY)

    def test_missing_column_raises(self):
        df = customers_frame().drop(columns=["country"])
        with pytest.raises(DataQualityError, match="schema: Missing required columns"):
            validate_customers(df, today=TODAY)


class TestProductsQuality:
    def test_valid_products_pass_including_zero_cost(self):
        validate_products(products_frame(unit_cost=0))

    def test_duplicate_product_raises(self):
        row = products_frame().iloc[0].to_dict()
        df = products_frame(rows=[row, dict(row, product_name="Other")])
        with pytest.raises(DataQualityError, match="duplicate:") as exc:
            validate_products(df)
        assert "product_id" in str(exc.value)

    def test_negative_cost_and_zero_price_raise(self):
        df = products_frame(unit_cost=-0.01, unit_price=0)
        with pytest.raises(DataQualityError, match="range: unit_price") as exc:
            validate_products(df)
        message = str(exc.value)
        assert "outside > 0" in message
        assert "range: unit_cost" in message
        assert "outside >= 0" in message

    def test_null_category_raises(self):
        df = products_frame(category=None)
        with pytest.raises(DataQualityError, match="null: category"):
            validate_products(df)

    def test_missing_column_raises(self):
        df = products_frame().drop(columns=["product_name"])
        with pytest.raises(DataQualityError, match="schema: Missing required columns"):
            validate_products(df)

    def test_extra_column_is_allowed(self):
        df = products_frame()
        df["supplier"] = "acme"
        validate_products(df)


class TestChecksFailLoudly:
    """The individual checks raise even when a caller does not use validate_*."""

    def test_null_check_names_every_bad_column(self):
        df = pd.DataFrame({"order_id": [None, "o2"], "status": ["", "shipped"]})
        with pytest.raises(DataQualityError, match="null: order_id") as exc:
            check_not_null(df, ["order_id", "status"], "orders")
        assert "null: status: 1 null or blank value(s)" in str(exc.value)

    def test_unique_check_raises(self):
        df = pd.DataFrame({"product_id": ["p1", "p1"]})
        with pytest.raises(DataQualityError, match="duplicate: 2 row"):
            check_unique(df, ["product_id"], "products")

    def test_range_check_rejects_boundary(self):
        df = pd.DataFrame({"quantity": [1, 0], "unit_price": [0.01, 10]})
        with pytest.raises(DataQualityError, match="range: quantity"):
            check_ranges(
                df,
                [{"column": "quantity", "gt": 0}, {"column": "unit_price", "gt": 0}],
                "orders",
            )

    def test_email_check_matches_staging_rule(self):
        df = pd.DataFrame({"email": ["ok@shop.test", "missing-at"]})
        with pytest.raises(DataQualityError, match="missing '@'"):
            check_email(df)
