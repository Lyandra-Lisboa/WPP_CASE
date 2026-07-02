from unittest.mock import patch, MagicMock
import pytest
import requests
from src.api_client import APIClient

CREDS = {"client_id": "c_id", "client_secret": "c_sec", "jwt_key": "j_key"}

def _token_resp(token="tok123", expires_in=600):
    m = MagicMock()
    m.status_code = 200
    m.json.return_value = {"access_token": token, "token_type": "Bearer", "expires_in": expires_in}
    m.raise_for_status.return_value = None
    return m

def _data_resp(data):
    m = MagicMock()
    m.status_code = 200
    m.json.return_value = data
    m.raise_for_status.return_value = None
    return m


@patch("src.api_client.requests.post")
def test_constructor_fetches_token_with_correct_payload(mock_post):
    mock_post.return_value = _token_resp()
    client = APIClient(CREDS)
    assert client.access_token == "tok123"
    payload = mock_post.call_args[1]["json"]
    assert payload["resource"] == "get_access_token"
    assert payload["credentials"]["grant_type"] == "client_credentials"
    assert payload["credentials"]["client_id"] == "c_id"
    assert payload["credentials"]["client_secret"] == "c_sec"
    assert payload["credentials"]["jwt_key"] == "j_key"


@patch("src.api_client.requests.post")
def test_post_injects_access_token_into_payload(mock_post):
    mock_post.side_effect = [_token_resp(), _data_resp({"process_id": "p1"})]
    client = APIClient(CREDS)
    result = client.post({"resource": "generate_report"})
    assert result == {"process_id": "p1"}
    call_payload = mock_post.call_args[1]["json"]
    assert call_payload["access_token"] == "tok123"
    assert call_payload["resource"] == "generate_report"


@patch("src.api_client.requests.post")
@patch("src.api_client.time.time")
def test_token_refreshed_when_near_expiry(mock_time, mock_post):
    mock_time.return_value = 0
    mock_post.return_value = _token_resp()
    client = APIClient(CREDS)  # first auth at t=0, expiry set to 570

    mock_time.return_value = 580  # past the 570s refresh threshold
    mock_post.return_value = _token_resp(token="tok456")
    mock_post.side_effect = [_token_resp(token="tok456"), _data_resp({})]
    _ = client.post({"resource": "check_report"})

    assert mock_post.call_count == 3  # initial auth + refresh + data call
    assert client.access_token == "tok456"


@patch("src.api_client.requests.post")
def test_raises_on_http_error(mock_post):
    m = MagicMock()
    m.raise_for_status.side_effect = Exception("401 Unauthorized")
    mock_post.return_value = m
    with pytest.raises(Exception, match="401"):
        APIClient(CREDS)


def _http_error_resp(status_code):
    m = MagicMock()
    m.status_code = status_code
    err = requests.exceptions.HTTPError(f"{status_code} error")
    err.response = m
    m.raise_for_status.side_effect = err
    return m


@patch("src.api_client.time.sleep")
@patch("src.api_client.requests.post")
def test_post_retries_on_connection_error_then_succeeds(mock_post, mock_sleep):
    mock_post.side_effect = [
        _token_resp(),
        requests.exceptions.ConnectionError("refused"),
        _data_resp({"process_id": "p1"}),
    ]
    client = APIClient(CREDS)
    result = client.post({"resource": "generate_report"})
    assert result == {"process_id": "p1"}
    assert mock_post.call_count == 3
    mock_sleep.assert_called_once()


@patch("src.api_client.time.sleep")
@patch("src.api_client.requests.post")
def test_post_retries_on_5xx_then_succeeds(mock_post, mock_sleep):
    mock_post.side_effect = [_token_resp(), _http_error_resp(503), _data_resp({"ok": True})]
    client = APIClient(CREDS)
    result = client.post({"resource": "check_report"})
    assert result == {"ok": True}
    assert mock_post.call_count == 3


@patch("src.api_client.time.sleep")
@patch("src.api_client.requests.post")
def test_post_raises_after_max_retries_exhausted(mock_post, mock_sleep):
    mock_post.side_effect = [
        _token_resp(),
        requests.exceptions.ConnectionError("down"),
        requests.exceptions.ConnectionError("down"),
        requests.exceptions.ConnectionError("down"),
    ]
    client = APIClient(CREDS)
    with pytest.raises(requests.exceptions.ConnectionError):
        client.post({"resource": "check_report"})
    assert mock_post.call_count == 4  # 1 auth + 3 retry attempts


@patch("src.api_client.time.sleep")
@patch("src.api_client.requests.post")
def test_post_does_not_retry_on_4xx_error(mock_post, mock_sleep):
    mock_post.side_effect = [_token_resp(), _http_error_resp(400)]
    client = APIClient(CREDS)
    with pytest.raises(requests.exceptions.HTTPError):
        client.post({"resource": "check_report"})
    assert mock_post.call_count == 2  # auth + one failed attempt, no retry
    mock_sleep.assert_not_called()


@patch("src.api_client.time.sleep")
@patch("src.api_client.requests.post")
def test_retry_backoff_is_exponential(mock_post, mock_sleep):
    mock_post.side_effect = [
        _token_resp(),
        requests.exceptions.ConnectionError("down"),
        requests.exceptions.ConnectionError("down"),
        _data_resp({"ok": True}),
    ]
    client = APIClient(CREDS)
    client.post({"resource": "check_report"})
    sleep_calls = [c.args[0] for c in mock_sleep.call_args_list]
    assert sleep_calls == [0.5, 1.0]
