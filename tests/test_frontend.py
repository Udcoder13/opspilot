from pathlib import Path

import pytest
import requests
from streamlit.testing.v1 import AppTest

from frontend.api_client import ApiClient, ApiError

APP = str(Path(__file__).parent.parent / "frontend" / "app.py")


@pytest.mark.parametrize("error,text", [
    (requests.ConnectionError(), "Cannot reach"), (requests.Timeout(), "too long")])
def test_client_errors_are_readable(monkeypatch, error, text):
    def fail(*args, **kwargs):
        raise error
    monkeypatch.setattr(requests, "request", fail)
    with pytest.raises(ApiError, match=text):
        ApiClient().request("GET", "health/")


def test_ui_shows_backend_down(monkeypatch):
    monkeypatch.setenv("OPSPILOT_API_URL", "http://127.0.0.1:1/api")
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception and "Cannot reach" in app.error[0].value
