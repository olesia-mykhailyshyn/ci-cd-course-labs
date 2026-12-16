import hashlib
import json
import logging
import os
import socket
import time
import uuid
from pathlib import Path

os.environ.setdefault("PROMETHEUS_DISABLE_CREATED_SERIES", "true")

import flask.cli
from flask import Flask, Response, g, has_request_context, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest
from werkzeug.exceptions import HTTPException

app = Flask(__name__)

APP_ENV = os.environ.get("APP_ENV", "local")
LOG_LEVEL = os.environ.get("LOG_LEVEL", "info")
CAT_GREETING = os.environ.get("CAT_GREETING", "meow")
CATS_PER_PAGE = int(os.environ.get("CATS_PER_PAGE", "3"))
APP_SECRET = os.environ.get("APP_SECRET", "")
DATABASE_URL = os.environ.get("DATABASE_URL", "")
GIT_SHA = os.environ.get("GIT_SHA", "unknown")
IMAGE_DIGEST = os.environ.get("IMAGE_DIGEST", "unknown")
DB_RETRIES = int(os.environ.get("DB_RETRIES", "30"))
COUNTER_FILE = Path(os.environ.get("COUNTER_FILE", "/tmp/visits.txt"))

CATALOGUE = [
    {"sku": "cat-001", "name": "Marsik", "price": 42.0},
    {"sku": "cat-002", "name": "Sirko", "price": 37.5},
    {"sku": "cat-003", "name": "Barsik", "price": 55.0},
    {"sku": "cat-004", "name": "Murchyk", "price": 29.0},
    {"sku": "cat-005", "name": "Lapka", "price": 61.0},
]

REGISTRY = CollectorRegistry()
REQUESTS = Counter(
    "app_requests", "Requests served, by route and status.", ["route", "status"], registry=REGISTRY
)
ERRORS = Counter("app_errors", "Requests that ended in a 5xx.", registry=REGISTRY)
LATENCY = Histogram(
    "app_request_seconds",
    "Time to serve a request.",
    buckets=[0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0],
    registry=REGISTRY,
)


def log(level, message, **fields):
    line = {"ts": round(time.time(), 3), "level": level, "message": message, "env": APP_ENV}
    if has_request_context() and "request_id" in g:
        line["request_id"] = g.request_id
    line.update(fields)
    print(json.dumps(line), flush=True)


def fingerprint(value):
    if not value:
        return "unset"
    return hashlib.sha256(value.encode()).hexdigest()[:12]


def config_hash():
    material = {
        "log_level": LOG_LEVEL,
        "cat_greeting": CAT_GREETING,
        "cats_per_page": CATS_PER_PAGE,
        "app_secret": fingerprint(APP_SECRET),
        "database": fingerprint(DATABASE_URL),
    }
    blob = json.dumps(material, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def _db():
    import psycopg

    return psycopg.connect(DATABASE_URL, connect_timeout=3)


def init_db():
    for attempt in range(1, DB_RETRIES + 1):
        try:
            with _db() as conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS visits ("
                    "  id serial PRIMARY KEY, at timestamptz DEFAULT now())"
                )
            log("info", "db ready", attempts=attempt)
            return True
        except Exception as exc:  # noqa: BLE001
            log("warning", "db not ready", attempt=attempt, of=DB_RETRIES, error=str(exc)[:200])
            time.sleep(1)
    log("error", "giving up on the database, /visits will answer 503")
    return False


def bump_db():
    with _db() as conn:
        conn.execute("INSERT INTO visits DEFAULT VALUES")
        return conn.execute("SELECT count(*) FROM visits").fetchone()[0]


def bump_file():
    COUNTER_FILE.parent.mkdir(parents=True, exist_ok=True)
    n = int(COUNTER_FILE.read_text().strip() or 0) if COUNTER_FILE.exists() else 0
    n += 1
    COUNTER_FILE.write_text(str(n))
    return n


@app.before_request
def start():
    g.request_id = (request.headers.get("X-Request-ID") or "")[:64] or uuid.uuid4().hex
    g.started = time.perf_counter()
    log(
        "info",
        "request started",
        method=request.method,
        route=route_of(),
        forwarded_for=request.headers.get("X-Forwarded-For"),
    )


@app.after_request
def finish(response):
    elapsed = time.perf_counter() - g.started
    route = route_of()
    REQUESTS.labels(route=route, status=str(response.status_code)).inc()
    LATENCY.observe(elapsed)
    if response.status_code >= 500:
        ERRORS.inc()
    response.headers["X-Request-ID"] = g.request_id
    log(
        "error" if response.status_code >= 500 else "info",
        "request finished",
        route=route,
        status=response.status_code,
        ms=round(elapsed * 1000, 2),
    )
    return response


@app.errorhandler(Exception)
def failed(exc):
    if isinstance(exc, HTTPException):
        return exc
    log("error", "unhandled error", error=repr(exc)[:300])
    return jsonify(error="internal error", request_id=g.get("request_id")), 500


def route_of():
    # the route template, never the raw path: a path that matched nothing is one series
    return request.url_rule.rule if request.url_rule else "unmatched"


@app.get("/health")
def health():
    return "ok\n"


@app.get("/ready")
def ready():
    body = {
        "env": APP_ENV,
        "config": config_hash(),
        "greeting": CAT_GREETING,
        "log_level": LOG_LEVEL,
        "cats_per_page": CATS_PER_PAGE,
        "secret": fingerprint(APP_SECRET),
        "database": fingerprint(DATABASE_URL),
        "store": "postgres" if DATABASE_URL else "file",
    }
    try:
        if DATABASE_URL:
            with _db() as conn:
                conn.execute("SELECT 1")
        return jsonify(ready=True, **body)
    except Exception as exc:  # noqa: BLE001
        return jsonify(ready=False, error=str(exc)[:200], **body), 503


@app.get("/whoami")
def whoami():
    return jsonify(
        host=socket.gethostname(),
        env=APP_ENV,
        instance=os.environ.get("INSTANCE_ID", socket.gethostname()),
        forwarded_for=request.headers.get("X-Forwarded-For"),
        request_id=g.request_id,
    )


@app.get("/version")
def version():
    return jsonify(sha=GIT_SHA, digest=IMAGE_DIGEST, env=APP_ENV)


@app.get("/visits")
def visits():
    try:
        n = bump_db() if DATABASE_URL else bump_file()
        return jsonify(visits=n, store="postgres" if DATABASE_URL else "file", env=APP_ENV)
    except Exception as exc:  # noqa: BLE001
        log("error", "visits failed", error=str(exc)[:200])
        return jsonify(error=str(exc)[:200], store="postgres" if DATABASE_URL else "file"), 503


@app.get("/cats")
def cats():
    try:
        page = max(1, int(request.args.get("page", "1")))
    except ValueError:
        return jsonify(error="page must be a number"), 400
    start_at = (page - 1) * CATS_PER_PAGE
    return jsonify(
        greeting=CAT_GREETING,
        env=APP_ENV,
        page=page,
        per_page=CATS_PER_PAGE,
        total=len(CATALOGUE),
        cats=CATALOGUE[start_at : start_at + CATS_PER_PAGE],
    )


@app.get("/boom")
def boom():
    if APP_ENV == "prod":
        return jsonify(error="not found"), 404
    raise RuntimeError("a 500 on purpose, to see the error counter move")


@app.get("/metrics")
def metrics():
    return Response(generate_latest(REGISTRY), mimetype=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    logging.getLogger("werkzeug").disabled = True
    flask.cli.show_server_banner = lambda *args, **kwargs: None
    if DATABASE_URL:
        init_db()
    port = int(os.environ.get("PORT", "8080"))
    log("info", "catshop up", port=port, config=config_hash(), store="postgres" if DATABASE_URL else str(COUNTER_FILE))
    app.run(host="0.0.0.0", port=port, threaded=True)
