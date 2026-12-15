import importlib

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
