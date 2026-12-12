# Drift

Run on the course server: [lab 4 drift #48971815428](https://github.com/olesia-mykhailyshyn/ci-cd-course-labs/actions/runs/48971815428), 12 Dec 2026, against the stack applied by [lab 4 #48971127649](https://github.com/olesia-mykhailyshyn/ci-cd-course-labs/actions/runs/48971127649).

## The experiment

One web copy is stopped behind Terraform's back, through the Docker API the pipeline already talks to (`DOCKER_HOST` from the course certificate), not by hand on the server. The state still records the copy as running.

```
stopping catshop-web-1
```

## What the users saw

Nothing. **20 of 20 requests to `/health` returned 200** while the copy was down. Two lines in `nginx.conf.tftpl` decide this: `proxy_next_upstream error timeout http_502 http_503 http_504` and `proxy_connect_timeout 1s`. A stopped container refuses the connection instantly; with these lines the proxy retries the other copy inside the same request, so the refusal never reaches the caller.

## What the plan said

```
  # docker_container.web[1] will be created
Plan: 1 to add, 0 to change, 0 to destroy.
plan exit code: 2
resources to repair: ['docker_container.web[1]']
```

Exactly **one** resource, the stopped copy. Not the network, the volume or the database, which really are still there.

## Why Terraform knew

`plan` refreshes the state against the real world before comparing: it asks the Docker API about every resource in the state, and the provider reports `web[1]` as not running, so it no longer matches what the configuration declares.

## The repair

```
docker_container.web[1]: Creation complete after 5s
Apply complete! Resources: 1 added, 0 changed, 0 destroyed.
distinct copies answering after repair: 2
```

`/whoami` returned two names again. No hand-editing on the server: the same `apply` that builds the place also fixes it.

## If the state had been deleted instead of the container

Terraform would have lost its record of everything it made, while the containers kept running. The next `plan` would see an empty state and propose creating all nine resources again, on top of the ones already there, and fail on the names already taken. The container was the safe thing to lose; the state was not.
