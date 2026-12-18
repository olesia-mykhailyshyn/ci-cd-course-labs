# Lab 4 — decisions

Each: what we chose, what we rejected, what it costs. Accepted 2026-11-28.

## ADR-01 · Providers: kreuzwerker/docker and hashicorp/random

- **Chose:** `kreuzwerker/docker ~> 3.0` (required by the lab) and `hashicorp/random ~> 3.6` for the password. `required_version >= 1.9.0`, which the course's Terraform 1.9.8 and my local 1.15.4 both satisfy.
- **Price:** a second provider to download.

## ADR-02 · Web copies: one resource with `count`

- **Chose:** `docker_container.web` with `count = var.replicas`, named `catshop-web-${count.index}`. The default was 2; the "raise it to three" bonus (#5) made it 3, and that is what runs now.
- **Rejected:** two near-identical blocks. Raising to three would then mean editing the file twice, and the grader checks for `count`.
- **Price:** an apply with no `TF_VAR_replicas` starts three copies, one more than the lab asks for. Three nginx copies cost a few MB of the 512 MB.
- **Fixed after review:** the default is 2 again, and the three-copy bonus is a run with `-var replicas=3`.

## ADR-03 · The proxy config is generated; the web config is static

- **Chose:** `nginx.conf.tftpl` rendered with `templatefile(...)`, its upstream list built by `%{ for host in web_hosts }` over `docker_container.web[*].name`. The web copies get a static `web.conf` read with `file(...)`.
- **Rejected:** typing `web-0`, `web-1` into the template. Then `count = 3` renders nothing new — the most common way to get this lab wrong.
- **Price:** two config files instead of one.

## ADR-04 · Configs reach the containers with `upload`, not a host mount

- **Chose:** `upload { content = ..., file = "/etc/nginx/conf.d/default.conf" }` on the proxy and each web copy.
- **Rejected:** a `volumes` host path. On the course server the host filesystem is not ours, so there is no file there to mount; `upload` sends the content over the Docker API.
- **Price:** the content lives in the Terraform state as well.

## ADR-05 · The database password is a `random_password`

- **Chose:** `random_password.db`, uploaded as the file `/run/secrets/db_password` and read through `POSTGRES_PASSWORD_FILE`. Measured: the only matching line in `docker inspect catshop-db` is `POSTGRES_PASSWORD_FILE=/run/secrets/db_password`.
- **Changed:** it used to be the `POSTGRES_PASSWORD` env, where `docker inspect` printed it to anyone who can reach the engine.
- **Rejected:** a typed literal (it would be in git forever) and a plain variable (someone has to set it). `random_password` is stable across applies, so it does not cause churn.
- **Price:** the password is still readable in the state, which is the point of the "state is a secret" bonus. The file is readable inside the container too, but it is no longer in the container's metadata.

## ADR-06 · Only the proxy publishes a port

- **Chose:** the proxy has `ports { internal = 80, external = var.port, ip = var.bind_ip }`; the database and web copies have no `ports`. Everything finds everything else by name on `docker_network.catshop`.
- **Price:** nothing from the host can reach the web copies or the database directly — which is the point.

## ADR-07 · `output "url"` works locally and on the server

- **Chose:** `url = var.public_url != "" ? var.public_url : "http://${var.bind_ip}:${var.port}"`. Locally there is no `public_url`, so the output is the loopback address the probe can reach; on the server the certificate step sets `TF_VAR_public_url` to the real `https://grizik.tech/<login>/`.
- **Price:** one conditional.

## ADR-08 · State: `backend "http"` on the course server

- **Chose:** `backend.tf` holds only `backend "http"`, `lock_method = "POST"`, `unlock_method = "DELETE"` and `retry_wait_min`. The address, `lock_address` and `unlock_address` come in at `terraform init` with `-backend-config`. The deploy workflow and my drift and state workflows compute them with `catshop-state` from the login in the run's token. The password is not in the file: each run mints a one-hour OIDC token and passes it as `TF_HTTP_PASSWORD`.
- **Changed:** the first version had the address with my login written in the file. That file could serve only one state, and the course grader now warns about it (`state:partial`). Lab 5 needs one block to serve three states.
- **Why changed:** the lab first asked for HCP Terraform `cloud {}`. HashiCorp incident qne2h4f7 blocked free-tier accounts from creating an organization, so on 2026-12-09 the course moved state to its own http backend.
- **Rejected:** `backend "local"` (dies with the runner), no backend at all (every run starts from nothing), and an http backend without `lock_address` (it then locks nothing, silently).
- **Price:** the state, with its password (ADR-05), sits on the course server, readable by whoever runs it.

## ADR-09 · Deploy with the assignment's caller; apply on main

- **Chose:** `.github/workflows/lab-04.yml` is the assignment's file. A `deploy` job calls the course workflow with `path`, `state_name: lab-04`, `state_audience: catshop-tfstate` and `tf_http_username: oidc`, with no secrets. A manual run adds `mode` (apply or plan) and `reset`. There is also a `section · config` job. It plans on a pull request, applies on `main`, and applies on a manual run from any branch.
- **Rejected:** `mode: apply` hard-coded on a branch. It breaks the plan-then-apply shape the lecture teaches.
- **Price:** a manual run from the branch replaces whatever was deployed — there is one space and one state per student. The state lock stops two runs doing it at once.

## ADR-10 · Drift is its own workflow, targeting a web copy

- **Chose:** `.github/workflows/lab-04-drift.yml`, run by hand. It gets the certificate, stops a container whose name contains `web` (never the proxy or the database), proves the URL stays up, runs `plan -detailed-exitcode` (expects 2 and one resource), then applies.
- **Rejected:** the deploy workflow's built-in `drift_check`, which stops the first container `docker ps` lists — possibly the proxy, which would take the site down and defeat the failover half of the experiment.
- **Price:** a second workflow file.

## ADR-11 · Failover: `proxy_next_upstream` and a short connect timeout

- **Chose:** in the proxy config, `proxy_next_upstream error timeout http_502 http_503 http_504` and `proxy_connect_timeout 1s`, with `max_fails=1 fail_timeout=2s` on each upstream.
- **Why:** a stopped container refuses connections instantly; without these lines that refusal is what the caller gets. With them, the proxy tries the other copy inside the same request. Proven locally: 20/20 requests answered 200 with one copy stopped.
- **Price:** on a cold start the proxy can briefly pin to one copy before the split evens out; the probe retries for this.

## ADR-12 · Docs in `lab-04/docs/`, `DRIFT.md` at the lab root

- **Chose:** `SPEC.md` and `ADR.md` under `lab-04/docs/`; `DRIFT.md` at `lab-04/DRIFT.md`, where the grader reads it by name.
- **Price:** `docs/` is content the image does not need, but this lab builds no image, so nothing to exclude.

## ADR-13 · Provider versions are locked

- **Chose:** `lab-04/terraform/.terraform.lock.hcl` is committed. It pins docker `3.9.0` and random `3.9.1`, with hashes for `linux_amd64` (the runner) and `darwin_arm64` (my laptop).
- **Why:** `~> 3.0` alone lets `init` pick any 3.x. A classmate measured `3.0.2` producing a non-empty second plan (`network_mode = "bridge" -> null # forces replacement` on every container) where `3.9.0` gives `No changes`.
- **Changed:** the first version deleted the lock file as noise.
- **Price:** an upgrade is a deliberate `terraform init -upgrade` and a commit.

## ADR-14 · The proxy's upstream list is static

- **Chose:** the upstream names are resolved once, when nginx starts, with no `resolve` and no `zone`.
- **Why:** this keeps the drift result exact. Stopping one copy makes `plan` report one resource, and the proxy keeps answering from the others.
- **Price:** a copy that comes back on a different address is unreachable until the proxy is replaced. In the drift run Docker gave the repaired copy back its address, and `/whoami` showed two names again. That is luck, not a guarantee. Lab 5 does not rely on it: its proxy is replaced with the copies.
