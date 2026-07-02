import time
from src.api_client import APIClient


def generate_report(client: APIClient, start: str, end: str) -> str:
    resp = client.post({
        "resource": "generate_report",
        "period": {"start": start, "end": end},
    })
    return resp["process_id"]


def wait_for_report(
    client: APIClient,
    process_id: str,
    poll_interval: int = 5,
    max_wait: int = 600,
) -> None:
    start = time.time()
    while True:
        resp = client.post({"resource": "check_report", "process_id": process_id})
        if resp.get("ready"):
            return
        if time.time() - start > max_wait:
            raise TimeoutError(f"Report {process_id} not ready after {max_wait}s")
        time.sleep(poll_interval)


def fetch_report(client: APIClient, process_id: str, report_type: str):
    return client.post({
        "resource": "get_data",
        "report_type": report_type,
        "process_id": process_id,
    })
