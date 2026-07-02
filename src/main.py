import json
import os
from pathlib import Path
from dotenv import load_dotenv
from src.api_client import APIClient
from src.pipeline import generate_report, wait_for_report, fetch_report
from src.transform import join_transactions_products, save_csv
from src.crossover import run_crossover

PLANEJADO_PATH   = "docs/planejado_lyandra-amaral.csv"
START_DATE       = "2026-06-01"
END_DATE         = "2026-06-30"
OUTPUT_DIR       = Path("output")

_REQUIRED_ENV_VARS = ["CLIENT_ID", "CLIENT_SECRET", "JWT_KEY"]


def _validate_env() -> None:
    missing = [var for var in _REQUIRED_ENV_VARS if not os.environ.get(var)]
    if missing:
        raise OSError(f"Missing required environment variables: {', '.join(missing)}")


def _validate_inputs(planejado_path: str) -> None:
    if not Path(planejado_path).exists():
        raise FileNotFoundError(f"Planejado file not found: {planejado_path}")


def main() -> None:
    load_dotenv()
    _validate_env()
    _validate_inputs(PLANEJADO_PATH)
    OUTPUT_DIR.mkdir(exist_ok=True)

    print("Loading credentials...")
    credentials = {
        "client_id": os.environ["CLIENT_ID"],
        "client_secret": os.environ["CLIENT_SECRET"],
        "jwt_key": os.environ["JWT_KEY"],
    }

    print("Authenticating...")
    client = APIClient(credentials)

    print(f"Generating report for {START_DATE} to {END_DATE}...")
    process_id = generate_report(client, START_DATE, END_DATE)
    print(f"  process_id: {process_id}")

    pid_path = OUTPUT_DIR / "process_ids.json"
    with open(pid_path, "w") as f:
        json.dump({"process_id": process_id, "period": {"start": START_DATE, "end": END_DATE}}, f, indent=2)
    print(f"  Saved -> {pid_path}")

    print("Waiting for report to be ready (polling every 10s)...")
    wait_for_report(client, process_id, poll_interval=10, max_wait=600)
    print("  Report ready.")

    print("Fetching transactions...")
    transactions = fetch_report(client, process_id, "transactions")

    print("Fetching products...")
    products = fetch_report(client, process_id, "products")

    print("Fetching media_performance...")
    media_performance = fetch_report(client, process_id, "media_performance")

    mp_path = str(OUTPUT_DIR / "media_performance.json")
    with open(mp_path, "w", encoding="utf-8") as f:
        json.dump(media_performance, f, indent=2, ensure_ascii=False)
    print(f"  Saved media_performance -> {mp_path}")

    print("Joining transactions + products...")
    joined_rows = join_transactions_products(transactions, products)
    tp_path = str(OUTPUT_DIR / "transactions_products.csv")
    save_csv(joined_rows, tp_path)
    print(f"  Saved {len(joined_rows)} rows -> {tp_path}")

    print("Running SQL crossover (Planejado vs Realizado)...")
    crossover_path = str(OUTPUT_DIR / "crossover.csv")
    run_crossover(mp_path, PLANEJADO_PATH, crossover_path)
    print(f"  Saved crossover -> {crossover_path}")

    print("\n=== Done. Output files: ===")
    for p in sorted(OUTPUT_DIR.iterdir()):
        size = p.stat().st_size
        print(f"  {p}  ({size:,} bytes)")


if __name__ == "__main__":
    main()
