import time
import requests

_API_URL = "https://us-central1-hitchhikers-magrathea.cloudfunctions.net/technical_test"

_MAX_RETRIES = 3
_BACKOFF_BASE = 0.5


class APIClient:
    def __init__(self, credentials: dict):
        self._credentials = credentials
        self._token: str | None = None
        self._token_expiry: float = 0.0
        self._refresh_token()

    def _refresh_token(self) -> None:
        payload = {
            "resource": "get_access_token",
            "credentials": {
                "grant_type": "client_credentials",
                "client_id": self._credentials["client_id"],
                "client_secret": self._credentials["client_secret"],
                "jwt_key": self._credentials["jwt_key"],
            },
        }
        data = self._post_with_retry(payload)
        self._token = data["access_token"]
        self._token_expiry = time.time() + data["expires_in"] - 30

    @property
    def access_token(self) -> str:
        if time.time() >= self._token_expiry:
            self._refresh_token()
        return self._token  # type: ignore[return-value]

    def post(self, payload: dict) -> dict:
        full_payload = {**payload, "access_token": self.access_token}
        return self._post_with_retry(full_payload)

    @staticmethod
    def _post_with_retry(payload: dict) -> dict:
        """Retries transient failures (connection errors, 5xx) with exponential
        backoff. Client errors (4xx) are not retried."""
        for attempt in range(_MAX_RETRIES):
            try:
                resp = requests.post(_API_URL, json=payload)
                resp.raise_for_status()
                return resp.json()
            except requests.exceptions.ConnectionError:
                if attempt == _MAX_RETRIES - 1:
                    raise
            except requests.exceptions.HTTPError as e:
                status = getattr(e.response, "status_code", None)
                if status is None or status < 500 or attempt == _MAX_RETRIES - 1:
                    raise
            time.sleep(_BACKOFF_BASE * (2 ** attempt))
