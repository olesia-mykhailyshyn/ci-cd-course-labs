# Lab 5 — what and how

## What

The catshop app runs twice on the course server, from one image built once:

- `https://grizik.tech/olesia-mykhailyshyn/integration/`
- `https://grizik.tech/olesia-mykhailyshyn/prod/`

Each environment has:

- its own Postgres
- its own network
- two app copies
- a proxy

The environments differ only in what their GitHub Environment hands them. Prod waits for integration to answer and for me to approve.

## Layout

| path | what |
|---|---|
| `lab-05/app/` | given `app.py`, Dockerfile, unit tests |
| `lab-05/edge/` | the front door: port, `catshop-edge` network, nginx; state `lab-05-edge` |
| `lab-05/modules/stack/` | one environment |
| `lab-05/envs/{integration,prod}/` | thin roots calling the module; states `lab-05-integration`, `lab-05-prod` |
| `lab-05/qa/` | the live suite run against integration before prod |
| `.github/workflows/lab-05.yml` | build → resolve → edge → integration → qa → prod |
| `.github/actions/terraform-deploy/` | init, plan, apply, wait-until-it-answers |

## Order

```
build (tests + push, once) → resolve (one digest) → edge → integration → qa → prod (approval)
```

| event | what runs |
|---|---|
| pull request | build without push, then edge and integration **plan only**; QA and prod do not run |
| push to main | everything applies; prod waits for approval |
| manual run with `image` | rollback: no build, the given digest goes through integration, QA and prod |
| manual run with `clear_space` | removes every container in my space before the edge applies (once, to free lab 4's port) |

## Done when

- `lab 5 · checks` is green in all three sections
- both `/ready` hashes differ, and both `/version` digests are the same
- `PROMOTION.md` has the digest, the two deployment URLs and the run
- the bonuses are answered in the pull request
