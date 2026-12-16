# Queries

Asked of the course platform (`https://grizik.tech/obs/`) on 2026-12-16 at 16:32 UTC. That was after six minutes of traffic I generated against both environments:

- integration got a third of its requests on `/visits`, a `/boom` (the 500 on purpose) every ~20 rounds, and some unknown paths;
- prod got fewer `/visits` and no `/boom`.

Every query sums over `copy`, because each environment is two scrape targets.

## 1. Error rate by environment

```promql
sum by (env) (rate(app_errors_total{student="olesia-mykhailyshyn"}[5m]))
```

```
{env="integration"}  0.016666666666666666   (≈ 1 error per minute: the /boom calls)
{env="prod"}         0
```

As a share of all requests, from the same query divided by `sum by (env) (rate(app_requests_total{…}[5m]))`: integration `0.0065` (0.65 %), prod `0`. The unknown paths are 404s. They are in `app_requests_total{status="404"}` and not in the error counter.

## 2. p95 latency from the histogram

```promql
histogram_quantile(0.95,
  sum by (le, env) (rate(app_request_seconds_bucket{student="olesia-mykhailyshyn"}[5m])))
```

```
{env="integration"}  0.08083333333333328   (80.8 ms)
{env="prod"}         0.03844999999999996   (38.4 ms)
```

Integration is worse. The bucket boundaries mean the exact numbers are interpolation: integration's p95 falls in the 50–100 ms bucket, and prod's in the 25–50 ms bucket. The difference between the buckets is real. The decimals are not.

## 3. My own: how much of each environment's traffic hits the database

```promql
sum by (env) (rate(app_requests_total{student="olesia-mykhailyshyn", route="/visits"}[5m]))
  / sum by (env) (rate(app_requests_total{student="olesia-mykhailyshyn"}[5m]))
```

```
{env="integration"}  0.3584229390681004   (36 % of requests)
{env="prod"}         0.15958690568978956  (16 %)
```

The two environments answer this differently, and it explains query 2. `/visits` is the only route that goes to Postgres. Integration sends more than twice the share of its traffic there, and that is why its p95 sits one bucket higher. The `route` label makes this question answerable without opening a single log.

## Context

```
scrape_samples_scraped{student="olesia-mykhailyshyn"}
  integration copy 0: 23   integration copy 1: 23
  prod copy 0: 21          prod copy 1: 20
sum by (env) (rate(app_requests_total{…}[5m]))
  integration: 2.56 req/s   prod: 1.90 req/s
```
