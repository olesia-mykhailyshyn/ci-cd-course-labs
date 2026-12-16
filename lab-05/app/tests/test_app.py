import importlib
import json

import pytest


def load(monkeypatch, **env):
    for key in ("DATABASE_URL", "APP_SECRET", "CAT_GREETING", "LOG_LEVEL", "IMAGE_DIGEST", "APP_ENV"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    import app

    return importlib.reload(app).app.test_client()


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("COUNTER_FILE", str(tmp_path / "visits.txt"))
    return load(monkeypatch, APP_ENV="test", APP_SECRET="s3cret-value", IMAGE_DIGEST="sha256:" + "a" * 64)


def test_health(client):
    assert client.get("/health").data == b"ok\n"


def test_ready_without_a_database(client):
    body = client.get("/ready").get_json()
    assert body["ready"] is True
    assert body["store"] == "file"
    assert len(body["config"]) == 16


def test_secret_is_never_served(client):
    assert b"s3cret-value" not in client.get("/ready").data


def test_version_reports_the_deployed_digest(client):
    assert client.get("/version").get_json()["digest"] == "sha256:" + "a" * 64


def test_config_hash_changes_with_the_greeting(monkeypatch):
    one = load(monkeypatch, CAT_GREETING="meow").get("/ready").get_json()["config"]
    two = load(monkeypatch, CAT_GREETING="purr").get("/ready").get_json()["config"]
    assert one != two


def test_config_hash_ignores_the_environment_name(monkeypatch):
    one = load(monkeypatch, APP_ENV="integration").get("/ready").get_json()["config"]
    two = load(monkeypatch, APP_ENV="prod").get("/ready").get_json()["config"]
    assert one == two


def test_metrics_are_exposed(client):
    client.get("/cats")
    body = client.get("/metrics").data.decode()
    assert 'app_requests_total{route="/cats",status="200"} 1.0' in body
    assert "app_request_seconds_bucket" in body
    assert "app_errors_total 0.0" in body


def test_request_id_is_kept_or_made_up(client):
    assert client.get("/health", headers={"X-Request-ID": "abc-123"}).headers["X-Request-ID"] == "abc-123"
    assert len(client.get("/health").headers["X-Request-ID"]) == 32


def test_unknown_path_is_404_and_unmatched(client):
    assert client.get("/nope/7").status_code == 404
    body = client.get("/metrics").data.decode()
    assert 'route="unmatched",status="404"' in body
    assert "app_errors_total 0.0" in body


def test_a_500_moves_the_error_counter(client):
    assert client.get("/boom").status_code == 500
    assert "app_errors_total 1.0" in client.get("/metrics").data.decode()


def test_every_log_line_is_json(client, capsys):
    client.get("/cats", headers={"X-Request-ID": "rid-1"})
    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    records = [json.loads(line) for line in lines]
    assert [r["request_id"] for r in records] == ["rid-1", "rid-1"]
    assert {"level", "message"} <= set(records[0])


def test_a_bad_page_is_the_callers_error(client):
    assert client.get("/cats?page=abc").status_code == 400
    assert "app_errors_total 0.0" in client.get("/metrics").data.decode()


def test_no_500_on_purpose_in_prod(monkeypatch):
    assert load(monkeypatch, APP_ENV="prod").get("/boom").status_code == 404


def test_a_long_request_id_is_cut(client):
    assert len(client.get("/health", headers={"X-Request-ID": "x" * 5000}).headers["X-Request-ID"]) == 64
