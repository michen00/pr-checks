---
applyTo: '.github/workflows/*.yml'
---

# Workflow notes for AI agents

`tests/test_ci_jobs.py`, `tests/test_release_workflows.py` and `tests/test_workflow*.py` enforce the workflows' rules, and each workflow's comments explain its design. [RELEASING.md](../../RELEASING.md) describes the release workflows. `codecov.yml` uploads `main`'s coverage for the README badge and is the only workflow that grants `id-token: write`, which Codecov's OIDC upload needs; it must not run on `pull_request`, and `tests/test_workflows.py` fails if it does. Keep two rules by hand:

- Do not rename the job named `Run CI (3.13)`: the `main-protect` ruleset requires that context.
- Keep the actionlint image tag in `lint-github-actions.yml` equal to the actionlint hook's `rev` in `.pre-commit-config.yaml`.
