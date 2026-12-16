# catshop: from a laptop to two environments

My repository for the KSE CI/CD Basics course, autumn 2026. One application, the catshop, goes from
a container on a laptop to two environments on the course server. Each folder is one lab. It is
frozen once its pull request is merged.

Live:

- https://grizik.tech/olesia-mykhailyshyn/integration/
- https://grizik.tech/olesia-mykhailyshyn/prod/

## What the pipeline does today

A push to `main` that touches `lab-05/**` runs `.github/workflows/lab-05.yml`:

1. **Build.** The shared `_build-and-test.yml` runs the unit tests and builds the image once. It
   pushes the image to `ghcr.io/olesia-mykhailyshyn/catshop`.
2. **Resolve.** One job turns the build into one digest, `catshop@sha256:…`. Every later job gets
   that string and nothing else. A manual run can pass an older digest instead, which is a rollback
   with no build.
3. **Edge.** Terraform applies `lab-05/edge`: the one published port on `127.0.0.1` and the nginx
   that routes `/integration/` and `/prod/`.
4. **Integration.** Terraform applies `lab-05/envs/integration` with that environment's secrets.
   The job waits until `/version` reports the digest.
5. **QA.** The lab 3 suite (`_qa.yml`) runs against the live integration URL.
6. **Prod.** It runs only on `main`, after integration and QA, and only after a human approves it
   in the `prod` environment. It deploys the same digest with prod's own secrets.

Each of the three Terraform roots has its own remote, locked state on the course server
(`/tfstate/<login>/lab-05-edge`, `…-integration` and `…-prod`). No state file is in git. Each run
mints its own short-lived OIDC tokens: one for the server certificate, one for the state. No
credential is stored in the repository.

## The labs

| folder | what it is | pull request |
|---|---|---|
| `lab-01/` | Dockerfile, hardening, compose with Postgres, plus my own `tutoring` service | #1 |
| `lab-02/` | test, build and publish by digest to GHCR and Docker Hub | #2 |
| `lab-03/` | one reusable build-and-test workflow, a composite action, caches, a QA stage | #3 |
| `lab-04/` | Terraform on the course server: network, volume, Postgres, `count` web copies, proxy | #4, #5, #6 |
| `lab-05/` | three states, two GitHub Environments, one artifact promoted, rollback | #7, #8 |
| `lab-06/` | metrics, JSON logs with request ids, `/metrics` only for the scraper | #9 and after |

Decisions are in each lab's `docs/ADR.md`. Lab 5 also has a `PROMOTION.md`.

## Running things

| what | how |
|---|---|
| deploy everything | push to `main` under `lab-05/`, then approve `prod` |
| roll prod back | Actions → lab 5 → Run workflow → `image` = an earlier `…@sha256:…` |
| rebuild after the 48 h reaper | Actions → lab 5 → Run workflow, with no inputs |
| first run in a space another lab holds | Actions → lab 5 → Run workflow → `clear_space` |
| the app on a laptop | `cd lab-05/app && pip install -r requirements.txt && python app.py` |
| a local metrics platform | `cd lab-06/obs && docker compose up` |
