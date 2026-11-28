import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture
def spa_client(tmp_path, monkeypatch):
    static = tmp_path / "dist"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("<html>fake index</html>")
    (static / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "secret.txt").write_text("secret")
    monkeypatch.setenv("STATIC_DIR", str(static))
    return TestClient(create_app())


@pytest.mark.parametrize("path", ["/", "/accuracy", "/deep/link"])
def test_spa_fallback_returns_index(spa_client, path):
    response = spa_client.get(path)
    assert response.status_code == 200
    assert "fake index" in response.text
    assert response.headers["content-type"].startswith("text/html")


def test_assets_are_served(spa_client):
    assert spa_client.get("/assets/app.js").text == "console.log(1)"


def test_api_keeps_priority(spa_client):
    assert spa_client.get("/api/health").json()["status"] == "ok"
    missing = spa_client.get("/api/nope")
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Not Found"}


def test_cannot_escape_static_dir(spa_client):
    assert "secret" not in spa_client.get("/%2e%2e/secret.txt").text


def test_no_static_dir_means_no_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv("STATIC_DIR", str(tmp_path / "missing"))
    assert TestClient(create_app()).get("/").status_code == 404
