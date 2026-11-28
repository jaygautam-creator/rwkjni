import os

os.environ["DATA_SOURCE"] = "snapshot"

import httpx  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail loudly if anything tries a real HTTP request (TestClient uses its own transport)."""

    def refuse(*args, **kwargs):
        raise AssertionError("tests must not hit the network")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)


@pytest.fixture(scope="session")
def client():
    return TestClient(app)
