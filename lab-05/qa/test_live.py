import os

import requests

BASE = os.environ["QA_BASE_URL"].rstrip("/")
DIGEST = os.environ["QA_IMAGE"].split("@")[-1]
ENV = BASE.rsplit("/", 1)[-1]


def get(path):
    return requests.get(f"{BASE}{path}", timeout=10, headers={"Connection": "close"})


def test_health():
    assert get("/health").text.strip() == "ok"


def test_ready_with_its_own_database():
    body = get("/ready").json()
    assert body["ready"] is True
    assert body["store"] == "postgres"
    assert body["env"] == ENV


def test_secrets_are_set():
    body = get("/ready").json()
    assert body["secret"] != "unset"


def test_runs_the_digest_that_was_built():
    assert get("/version").json()["digest"] == DIGEST


def test_two_copies_answer():
    seen = {get("/whoami").json()["instance"] for _ in range(20)}
    assert len(seen) >= 2, seen


def test_visits_count_up():
    first = get("/visits").json()["visits"]
    second = get("/visits").json()["visits"]
    assert second > first


def test_unknown_route_is_404():
    assert get("/nope").status_code == 404
