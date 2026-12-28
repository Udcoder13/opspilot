"""HTTP client for the Django API. The UI never touches the database."""
import os

import requests


class ApiError(Exception):
    """A readable message for the UI."""


class ApiClient:
    def __init__(self, base_url: str | None = None, token: str | None = None) -> None:
        self.base_url = (base_url or os.getenv("OPSPILOT_API_URL") or "http://127.0.0.1:8000/api").rstrip("/")
        self.headers = {"X-API-Token": token} if token else {}

    def request(self, method: str, path: str, timeout: int = 15, **kwargs) -> dict:
        try:
            response = requests.request(
                method, f"{self.base_url}/{path}", headers=self.headers, timeout=timeout, **kwargs)
            body = response.json()
        except requests.Timeout:
            raise ApiError("The backend took too long. Check history before sending again.") from None
        except requests.ConnectionError:
            raise ApiError(f"Cannot reach the backend at {self.base_url}. Is Django running?") from None
        except (requests.RequestException, ValueError):
            raise ApiError("The backend returned an invalid response.") from None
        if not response.ok:
            error = body.get("error", {}) if isinstance(body, dict) else {}
            raise ApiError(error.get("message") or f"Request failed (HTTP {response.status_code}).")
        return body
