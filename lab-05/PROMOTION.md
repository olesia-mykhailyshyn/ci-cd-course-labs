# Promotion

One image, built once, promoted from integration to prod by digest.

## The digest

sha256:2d00aa9cfe96120af69e5a2f3d98ff37c623721ac7485773f1db82d1f03c6fb5

Full reference: `ghcr.io/olesia-mykhailyshyn/catshop@sha256:2d00aa9cfe96120af69e5a2f3d98ff37c623721ac7485773f1db82d1f03c6fb5`, built from commit `1d768b0`.

## The two deployments (Environments page)

- integration, deployment 8604734230, 2026-12-16 15:39 UTC:
  https://grizik.tech/olesia-mykhailyshyn/integration/
- prod, deployment 8604780494, 2026-12-16 15:40 UTC, after approval:
  https://grizik.tech/olesia-mykhailyshyn/prod/

Both list on https://github.com/olesia-mykhailyshyn/ci-cd-course-labs/deployments

## The run that put them there

https://github.com/olesia-mykhailyshyn/ci-cd-course-labs/actions/runs/49832223970

The order was build → resolve → edge → integration → QA → prod (approval). `/version` reports the same digest in both environments.

| | integration | prod |
|---|---|---|
| `/version` digest | `sha256:2d00aa9c…6fb5` | `sha256:2d00aa9c…6fb5` |
| `/ready` config | `d1650138eb1d7982` | `4c0a416e66989376` |
| greeting | `purr, this is integration` | `meow` |
| copies on `/whoami` | `integration-0`, `integration-1` | `prod-0`, `prod-1` |
