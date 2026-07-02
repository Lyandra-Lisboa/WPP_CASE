import csv
import os
import tempfile
import pytest
from src.transform import join_transactions_products, save_csv, FINAL_COLUMNS

TX = {
    "tx_001": {
        "date": "2026-06-01",
        "user_data": {"email": "a@b.com", "address": "1 St", "city": "Chicago", "state": "IL",
                      "name": "Alice", "birthdate": "1990-01-01", "zipcode": "60601", "phone_number": "555-0001"},
    }
}
PRODUCTS = [
    {
        "transaction_id": "tx_001",
        "products": [
            {"description": "Widget A", "SKU": "sku_001", "product_price": "9.99", "color": "red", "quantity": 2},
            {"description": "Widget B", "SKU": "sku_002", "product_price": "19.99", "color": "blue", "quantity": 1},
        ],
    }
]


def test_join_expands_each_product_to_a_row():
    rows = join_transactions_products(TX, PRODUCTS)
    assert len(rows) == 2


def test_join_row_has_all_required_columns():
    rows = join_transactions_products(TX, PRODUCTS)
    row = rows[0]
    assert row["transaction_id"] == "tx_001"
    assert row["date"] == "2026-06-01"
    assert row["user_city"] == "Chicago"
    assert row["user_state"] == "IL"
    assert row["SKU"] == "sku_001"
    assert row["description"] == "Widget A"
    assert row["color"] == "red"
    assert row["product_price"] == "9.99"
    assert row["quantity"] == 2


def test_join_skips_products_whose_transaction_is_missing():
    orphan = [{"transaction_id": "tx_999", "products": [{"SKU": "x"}]}]
    rows = join_transactions_products(TX, orphan)
    assert rows == []


def test_save_csv_writes_correct_column_order_and_header():
    rows = join_transactions_products(TX, PRODUCTS)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".csv", mode="w") as f:
        path = f.name
    try:
        save_csv(rows, path)
        with open(path, newline="") as f:
            reader = csv.DictReader(f)
            assert list(reader.fieldnames) == FINAL_COLUMNS
            data = list(reader)
        assert len(data) == 2
    finally:
        os.unlink(path)
