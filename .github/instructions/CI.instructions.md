---
applyTo: '.github/workflows/*.yml'
---

# Workflow notes for AI agents

`tests/test_ci_jobs.py`, `tests/test_release_workflows.py` and `tests/test_workflow*.py` enforce the workflows' rules, and each workflow's comments explain its design. [RELEASING.md](../../RELEASING.md) describes the release workflows. `codecov.yml` uploads `main`'s coverage for the README badge and is the only workflow that grants `id-token: write`, which Codecov's OIDC upload needs; it must not run on `pull_request`, and `tests/test_workflows.py` fails if it does. `pr-catchup.yml` merges `main` into each open pull request from this repository when `main` moves, as the App, and skips a pull request labeled `do not catch up`, which Release PR applies to its own; `tests/test_release_workflows.py` fails if the two labels stop matching. Release PR renders its pull request's body with `scripts/release/render-pr-body.sh` in the read-only `prepare` job, which hands it to the write job as an artifact; the script quotes the release's `CHANGELOG.md` section and fails when there is none. Release PR opens its pull request as the App, so its checks start, and with the default token when the App is not configured or its token cannot be minted; `tests/test_release_workflows.py` fails if that fallback goes or if the write job runs an action other than checkout, the App's token, download-artifact and create-pull-request. Keep two rules by hand:

- Do not rename the job named `Run CI (3.13)`: the `main-protect` ruleset requires that context.
- Keep the actionlint image tag in `lint-github-actions.yml` equal to the actionlint hook's `rev` in `.pre-commit-config.yaml`.
