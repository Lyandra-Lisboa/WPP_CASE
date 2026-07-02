import csv
from pathlib import Path

FINAL_COLUMNS = [
    "transaction_id", "date", "user_city", "user_state",
    "SKU", "description", "color", "product_price", "quantity",
]


def join_transactions_products(transactions: dict, products: list) -> list[dict]:
    rows = []
    for record in products:
        tx_id = record.get("transaction_id")
        tx = transactions.get(tx_id)
        if tx is None:
            continue
        user = tx.get("user_data", {})
        for p in record.get("products", []):
            rows.append({
                "transaction_id": tx_id,
                "date": tx.get("date", ""),
                "user_city": user.get("city", ""),
                "user_state": user.get("state", ""),
                "SKU": p.get("SKU", ""),
                "description": p.get("description", ""),
                "color": p.get("color", ""),
                "product_price": p.get("product_price", ""),
                "quantity": p.get("quantity", ""),
            })
    return rows


def save_csv(rows: list[dict], path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FINAL_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
