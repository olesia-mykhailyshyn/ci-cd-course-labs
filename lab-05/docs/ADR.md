# Lab 5 — decisions

Each: what we chose, what we rejected, what it costs. Accepted 2026-12-15.

## ADR-01 · Three roots, three states, and the front door is not an environment

- **Chose:** `edge/` (state `lab-05-edge`), `envs/integration/` (`lab-05-integration`), `envs/prod/` (`lab-05-prod`). The edge owns the one published port and the `catshop-edge` network.
- **Rejected:** one root with a loop over both environments. One state then holds both, and a destroy meant for integration takes prod. Also rejected: the port inside one environment, because then destroying it takes the other's front door.
- **Proven locally:** `terraform destroy` in `envs/integration` removed 10 resources. `/prod/health` stayed 200, `/integration/health` went to 502.
- **Price:** three applies per run, each with its own certificate and state token.

## ADR-02 · One module, two thin roots

- **Chose:** `modules/stack` holds one environment: network, volume, Postgres, two app copies from `count`, and a proxy. The two roots differ by two lines: `env` and `log_level`.
- **Rejected:** two copied stacks. A fix applied to one would be forgotten in the other.
- **Price:** the backend block is repeated three times. It has to be, because a file with an address serves only one state.

## ADR-03 · The image is built by the shared `_build-and-test.yml`

- **Chose:** `lab-05.yml` calls the lab 3 reusable workflow with `lab-path: lab-05/app`. It runs the unit tests (`lab-05/app/tests`) and then builds and pushes once. `GIT_SHA` comes in as a build arg.
- **Rejected:** a `docker/build-push-action` inside `lab-05.yml`. The lab 3 grader counts the files that build an image, and a second one turns `reuse:nocopy-build` red. This is the same lesson as the lab 2 review comment.
- **Price:** lab 5 depends on a file lab 3 owns. A change there now reaches three labs.

## ADR-04 · One digest, resolved once

- **Chose:** a `resolve` job turns the build output into `ghcr.io/<owner>/catshop@sha256:…`, checks the form, and checks the registry has it (`docker manifest inspect`). Every deploy job gets that string as `TF_VAR_image`. The module refuses anything that does not end in `@sha256:<64 hex>`.
- **Rollback:** a `workflow_dispatch` input `image` skips the build, and `resolve` passes the old digest on.
- **Pull requests:** nothing is pushed, so `resolve` hands a placeholder digest to the plan.
- **Rejected:** `docker buildx imagetools`. The lab 3 grader matches `docker build` as a substring, so it counts as a second build file.
- **Price:** the plan on a pull request shows a digest that does not exist.

## ADR-05 · Deploy jobs are plain jobs; the shared steps are a composite action

- **Chose:** `.github/actions/terraform-deploy` runs init with `-backend-config`, then plan, then apply when asked, then waits until `/health` answers and `/version` reports the digest. The edge, integration and prod jobs call it. The certificate and state steps stay in the job.
- **Rejected:** a reusable workflow per environment. A job that calls one cannot declare `environment:`, so it gets no environment secrets, no protection rule and no Deployment.
- **Price:** the cert and state steps are written three times.

## ADR-06 · Secrets and variables

- **Chose:** `DB_PASSWORD` and `APP_SECRET` are environment secrets. `CAT_GREETING` is an environment variable. All three have the same names in `integration` and `prod`, with different values.
- **Why:** a secret is never printed and is masked in logs. The greeting is not secret, and you want to see it in a log.
- **Rejected:** repository secrets with different names per environment. Then the job, not the environment, decides which value it reads.
- **Price:** the values are set by hand in Settings → Environments. The module refuses an empty or short value, so a forgotten secret fails the plan.

## ADR-07 · The app gets its own database role

- **Chose:** Postgres gets a random superuser password (`random_password.admin`). `db-start.sh` runs on **every** start: it creates the role `catshop` and the database `catshop` if they are missing, and sets the role's password to `DB_PASSWORD`. The app connects as `catshop`. The healthcheck logs in as `catshop`, so "healthy" means the app can log in.
- **Why:** the lab 1 review. The app only inserts and counts, so it does not need the superuser.
- **Rejected:** a script in `docker-entrypoint-initdb.d`. It runs only on an empty volume, so a rotated `DB_PASSWORD` never reaches the role. Measured: `FATAL: password authentication failed for user "catshop"`.
- **Proven locally:** deploy, redeploy with a new digest, then roll back and rotate the password. `/visits` went 1 → 2 → 3, so the data survived all three.
- **Passwords as files:** both passwords reach the database as uploaded files under `/run/secrets/`, with `POSTGRES_PASSWORD_FILE`. They do not go in `env`, so `docker inspect` no longer prints them. Measured: the only matching line in its env is `POSTGRES_PASSWORD_FILE=/run/secrets/admin_password`. The app still gets `DATABASE_URL` in its env, because the given `app.py` reads it from there.
- **Price:** the admin password lives in the state, which is a secret store anyway (lab 4). The start script is ours to maintain instead of the image's.

## ADR-08 · Each environment has its own network, and the database is not reachable from the other one

- **Chose:** `catshop-<env>` is an `internal` network holding Postgres and the app copies. Only the proxy also joins `catshop-edge`.
- **Proven locally:** from `catshop-prod-app-0`, `catshop-integration-db` does not resolve (`Temporary failure in name resolution`).
- **Price:** the apps cannot reach the internet. They do not need to.

## ADR-09 · The front door looks the environment up per request

- **Chose:** `resolver 127.0.0.11`, the upstream in a variable (`set $env_proxy catshop-<env>-proxy`), and `rewrite ^/<env>/(.*)$ /$1 break`. `/health` answers `ok` from the edge itself. Anything else is 404.
- **Why:** a literal upstream is resolved at start, and nginx refuses to start while the environment does not exist. With a variable, the trailing-slash form no longer strips the prefix, so the rewrite does it.
- **Proven locally:** with only the edge applied, `/health` gave 200, `/integration/health` and `/prod/health` gave 502, and `/nope` gave 404.
- **Price:** a missing environment answers 502, which looks like a bug and is not.

## ADR-10 · Only main reaches prod, and a human approves it

- **Chose:** `prod` has a required reviewer (me) and the deployment branch `main` only. The prod job is skipped on pull requests and off main.
- **Why skipped on pull requests:** the gate stops any job that claims `prod`, even a plan. Every pull request would wait for an approval.
- **Price:** the only plan a reviewer sees on a pull request is integration's and the edge's.

## ADR-11 · The lab 3 QA suite gates prod

- **Chose:** `_qa.yml` gained a `base-url` input. With it, the workflow skips pulling and composing and runs `lab-05/qa` against the live integration URL. Prod `needs` the QA job.
- **Rejected:** a second QA workflow. That would be the same copy problem as ADR-03.
- **Price:** `_qa.yml` now has two modes. The lab 3 call is unchanged.

## ADR-12 · The image stays in the public `catshop` package

- **Chose:** the same `ghcr.io/<owner>/catshop` package as labs 2 and 3. It is public, so the course server pulls it with no registry credential. Images are kept (`keep_locally`), because both environments run the same one.
- **Rejected:** a new package. New GHCR packages start private, and the server would need a token.
- **Price:** old digests pile up against the 2 GB quota. Only the app layer differs between them.

## ADR-13 · One run at a time per ref, never cancelled

- **Chose:** `concurrency: lab-05-<ref>` with `cancel-in-progress: false`, and `-parallelism=4`.
- **Why:** cancelling an apply leaves a half-applied environment and a held lock. The course box caps processes per user, and the docker provider opens one ssh session per call.
- **Price:** a second push waits for the first one.

## ADR-14 · A third environment that deploys nothing

- **Chose:** `review`, with a required reviewer and no job behind it.
- **Good for:** a place to record a human sign-off, for example a security or release review, that is not tied to a deploy.
- **Price:** nothing runs it, so it is only as useful as the habit of using it.

## ADR-15 · The plan says which configuration it is about to apply

- **Chose:** each root outputs `config_fingerprint`. It is built like `app.py` builds `/ready`'s `config`: the same five fields, `jsonencode` with sorted keys, and secrets entering as `sha256[:12]`.
- **Why `nonsensitive()`:** Terraform refuses an output derived from a sensitive value, because it might leak it. Here it is a 16-character prefix of a hash of hashes, which reveals nothing.
- **Proven locally:** `config_fingerprint = "80eebfd328d82c34"` in the plan, and the same value in `/integration/ready`.
- **Price:** if `app.py` changes its hash, this has to follow.

## ADR-16 · The environment proxy is replaced with the copies

- **Chose:** the proxy has `replace_triggered_by = [docker_container.app]`.
- **Why:** nginx resolves the `upstream` names once, at start. A new digest replaces the copies, and their names stay the same, so Terraform saw no reason to touch the proxy. It kept the old addresses and answered 502. This was found in review and reproduced locally.
- **Rejected:** a `resolve` per upstream server. It needs a shared zone and is newer in open-source nginx; one replace line is easier to read.
- **Price:** a few seconds without the proxy on every deploy and rollback. Right after it, the first requests can all land on one copy while the other is still starting.

## ADR-17 · Provider versions are locked

- **Chose:** each root commits its `.terraform.lock.hcl`: docker `3.9.0`, random `3.9.1`, with hashes for `linux_amd64` (the runner) and `darwin_arm64` (my laptop).
- **Why:** `~> 3.0` alone lets `init` pick any 3.x. A classmate measured `3.0.2` producing a non-empty second plan (`network_mode = "bridge" -> null # forces replacement`) where `3.9.0` gives `No changes`.
- **Price:** upgrading is a deliberate `terraform init -upgrade` and a commit.

## ADR-18 · The copies wait for a healthy database

- **Chose:** `depends_on = [docker_container.db]` on the app copies, with `wait = true` and a healthcheck that logs in as `catshop`.
- **Why:** `app.py` creates its table only at start and gives up after 30 tries of 1 s. A copy that starts before the database can log in answers `/visits` with 503 until it is restarted.
- **Price:** the copies no longer start in parallel with the database pull, so the first apply is slower.
