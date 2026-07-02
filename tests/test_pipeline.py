import pytest
from unittest.mock import MagicMock, patch
from src.pipeline import generate_report, wait_for_report, fetch_report


def make_client(*responses):
    client = MagicMock()
    client.post.side_effect = list(responses)
    return client


def test_generate_report_sends_correct_payload_and_returns_pid():
    client = make_client({"process_id": "proc_abc"})
    pid = generate_report(client, "2026-06-01", "2026-06-30")
    assert pid == "proc_abc"
    client.post.assert_called_once_with({
        "resource": "generate_report",
        "period": {"start": "2026-06-01", "end": "2026-06-30"},
    })


def test_wait_for_report_polls_until_ready():
    client = make_client(
        {"created_at": "2026-06-30T10:00:00", "ready": False},
        {"created_at": "2026-06-30T10:00:05", "ready": False},
        {"created_at": "2026-06-30T10:00:10", "ready": True},
    )
    with patch("src.pipeline.time.sleep") as mock_sleep:
        wait_for_report(client, "proc_abc", poll_interval=3)
    assert client.post.call_count == 3
    assert mock_sleep.call_count == 2
    mock_sleep.assert_called_with(3)


def test_wait_for_report_raises_timeout():
    client = MagicMock()
    client.post.return_value = {"ready": False}
    with patch("src.pipeline.time.sleep"), patch("src.pipeline.time.time") as mock_time:
        mock_time.side_effect = [0, 0, 700]  # start, loop check, elapsed check
        with pytest.raises(TimeoutError, match="proc_abc"):
            wait_for_report(client, "proc_abc", max_wait=600)


def test_fetch_report_sends_correct_payload():
    expected = [{"date": "2026-06-01", "platform": "Meta", "campaign_name": "x", "clicks": 10, "impressions": 100, "cost": 5.0}]
    client = make_client(expected)
    result = fetch_report(client, "proc_abc", "media_performance")
    assert result == expected
    client.post.assert_called_once_with({
        "resource": "get_data",
        "report_type": "media_performance",
        "process_id": "proc_abc",
    })
