# Lab 6 — decisions

Each: what we chose, what we rejected, what it costs. Accepted 2026-12-16.

## ADR-01 · `prometheus_client` with its own registry

- **Chose:** `prometheus_client==0.21.1`, a private `CollectorRegistry`, and `PROMETHEUS_DISABLE_CREATED_SERIES=true`. There are three metrics:
  - `app_requests_total{route,status}`
  - `app_errors_total`, with no labels
  - `app_request_seconds`, a histogram with no labels
- **Rejected:** the default registry. It adds about 30 `process_*` and `python_gc_*` series per copy, and every one of them is scraped from four targets.
- **Price:** no process metrics (CPU, memory, file descriptors) from the app itself.

## ADR-02 · Labels are bounded: the route template, never the path

- **Chose:** `route` is `request.url_rule.rule`, for example `/cats`, and `unmatched` when nothing matched. `status` is the response code.
- **Rejected:** the raw path, which makes one series per URL anybody types, and `request_id`, which makes one series per request.
- **Price:** `/cats?page=7` and `/cats` are one series. That is the point.

## ADR-03 · Buckets start at 1 ms

- **Chose:** `0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0` seconds.
- **Why:** measured locally, `/visits` took 26.6 ms (one database round trip). Routes without a database are faster. The default buckets start at 5 ms, so most requests would land in the first bucket, and p95 would read as "under 5 ms" whatever happens.
- **Price:** nothing above 1 s is split. A request that slow is already an incident.

## ADR-04 · The histogram has no `route` label

- **Chose:** one latency histogram per copy.
- **Why:** 13 series per copy instead of 13 × 8 routes. With four targets that is 52 series instead of more than 400. The grader warns over 400.
- **Price:** p95 is per environment, not per route. To find the slow route, the logs carry `route` and `ms` on every request.

## ADR-05 · Errors are 5xx, and only 5xx

- **Chose:** `app_errors_total` counts responses of 500 and above. A 404 stays a 404: the error handler returns `HTTPException`s unchanged. A bad `?page=` is a 400.
- **Rejected:** a catch-all handler that turns every exception into a 500. Then people guessing paths would move the error rate, which is what someone gets paged for.
- **The 500 on purpose:** `/boom` raises in integration and answers 404 in prod. Nobody on the internet can move prod's error counter.

## ADR-06 · Every log line is JSON, with one request id

- **Chose:** a `log()` helper prints `{"ts","level","message","env","request_id",…}`. Each request writes "request started" and "request finished", with the id from `X-Request-ID`. If the header is missing, the id is a new `uuid4`. Either way it is cut to 64 characters and returned in the response.
- **Also:** the werkzeug access log and the Flask banner are switched off, because they are plain text in the same stdout.
- **Price:** the development server stays. `app.py` runs one threaded process on purpose: counters live in memory, so a copy must be one process.

## ADR-07 · One metrics route per copy, generated; refused at the front door

- **Env proxy:** `location = /metrics/${i}` for each copy, from the same `hosts` list as the upstream. Raising `replicas` adds a route. A bare `/metrics` or an unknown copy answers 404 from nginx.
- **Edge:** one regex location for `/<env>/metrics…`, written above the environment routes. It returns 403 when `X-Forwarded-For` is set. Caddy sets that header on everything from the internet, and the scraper's loopback request has none.
- **Rejected:** the guard in the env proxy. The edge adds `X-Forwarded-For` to every request it forwards, so the scraper would be refused too.
- **Measured locally:**

  | path | no header (scraper) | with `X-Forwarded-For` |
  |---|---|---|
  | `/integration/metrics/0` | 200 | 403 |
  | `/integration/metrics/1` | 200 | 403 |
  | `/integration/metrics` | 404 | 403 |
  | `/integration/metrics/7` | 404 | 403 |
