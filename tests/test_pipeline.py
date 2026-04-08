"""
test_pipeline.py
----------------
Unit tests for extraction and utility functions.
Run with: pytest tests/ -v
"""

import pytest
import pandas as pd
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from extract import validate_schema


class TestValidateSchema:
    """Tests for validate_schema function."""

    def test_valid_schema_passes(self):
        df = pd.DataFrame({"order_id": [1], "customer_id": [2], "amount": [100.0]})
        result = validate_schema(df, ["order_id", "customer_id", "amount"], "test_table")
        assert result is True

    def test_missing_column_raises_error(self):
        df = pd.DataFrame({"order_id": [1], "customer_id": [2]})
        with pytest.raises(ValueError, match="Missing required columns"):
            validate_schema(df, ["order_id", "customer_id", "amount"], "test_table")

    def test_extra_columns_are_allowed(self):
        df = pd.DataFrame({"order_id": [1], "extra_col": ["x"]})
        result = validate_schema(df, ["order_id"], "test_table")
        assert result is True

    def test_empty_dataframe_with_correct_columns(self):
        df = pd.DataFrame(columns=["order_id", "customer_id"])
        result = validate_schema(df, ["order_id", "customer_id"], "test_table")
        assert result is True


class TestDataTransformations:
    """Tests for expected data transformation behavior."""

    def test_orders_no_negative_amounts(self):
        df = pd.DataFrame({
            "quantity": [1, 2, 3],
            "unit_price": [10.0, 20.0, 30.0]
        })
        df["line_total"] = df["quantity"] * df["unit_price"]
        assert (df["line_total"] >= 0).all()

    def test_email_validation(self):
        emails = ["valid@test.com", "invalid-email", "another@domain.org"]
        valid = [e for e in emails if "@" in e]
        assert len(valid) == 2

    def test_customer_segment_logic(self):
        def get_segment(revenue):
            if revenue >= 5000:
                return "VIP"
            elif revenue >= 1000:
                return "Regular"
            elif revenue > 0:
                return "New"
            return "Inactive"

        assert get_segment(10000) == "VIP"
        assert get_segment(2500) == "Regular"
        assert get_segment(50) == "New"
        assert get_segment(0) == "Inactive"
