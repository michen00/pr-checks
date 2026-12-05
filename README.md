# pr-checks

[![Build Status](https://img.shields.io/github/actions/workflow/status/michen00/pr-checks/CI.yml?branch=main&style=plastic)](https://github.com/michen00/pr-checks/actions/workflows/CI.yml)
[![License](https://img.shields.io/github/license/michen00/pr-checks?style=plastic)](LICENSE)

GitHub Actions that check a pull request's title and description before it merges.

## Status

0.x: the inputs and the findings format may change in a minor release. [Releases](https://github.com/michen00/pr-checks/releases) lists each version and what changed.

## What it checks

An error fails the step; a warning is an annotation and does not.

- **The title** answers to the title rules below, because a squash merge makes it the commit's subject.
- **The body** may not hold a fenced code block without a language tag, which is an error. A missing section the caller asked for, an unfilled `<placeholder>`, a TBD or TODO marker, or a markdownlint directive comment is a warning. Code blocks and code spans are not searched for leftovers.

A pull request whose author's login ends in `[bot]`, such as Dependabot's, is not checked.

### Title rules

| Rule | Finding | What breaks it |
| --- | --- | --- |
| `conventional` | error | A title not in the form `type(scope): description`, where the type is one of `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore` and `revert`, and the scope and a `!` before the colon are optional |
| `length` | error | More characters than `max-length` allows |
| `period` | error | A period at the end |
| `lowercase` | error | A capital letter at the start of the description's first word |
| `imperative` | warning | A first word that may not be imperative, such as `added` or `adding` |

The description is what follows a `word(scope):` prefix, or the whole title when there is none, and its first word is read past a leading ticket key such as `[PLT-12]`. Each rule runs whatever the others find, so a title with no prefix is still checked for its length and its final period.

`skip-title-rules` turns rules off by name. A repository whose titles are not Conventional Commits skips `conventional`, and also `lowercase` when its titles open on a capital, as `Add retries to the uploader` does:

```yaml
with:
  skip-title-rules: conventional lowercase
```

## Usage

```yaml
name: PR checks
on:
  pull_request:
    types: [opened, edited, synchronize, reopened]
permissions:
  contents: read
jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - uses: michen00/pr-checks@<commit SHA> # vX.Y.Z
        with:
          required-sections: |
            Summary
            Testing
```

Pin each action to the commit a release's tag points at, with the release in a trailing comment, so that Dependabot moves the two together. `gh api repos/michen00/pr-checks/commits/vX.Y.Z --jq .sha` prints that commit. Where an Actions policy allows tags, `michen00/pr-checks@v0` follows each 0.y.z release instead.

The action checks out nothing. It sets up uv with `astral-sh/setup-uv`, which puts uv on the job's `PATH` for later steps, and runs on the runner's own `python3`, which must be 3.12 or later; CI tries it on `ubuntu-24.04` and `ubuntu-latest`.

| Input | Default | Meaning |
| --- | --- | --- |
| `max-length` | `50` | The most characters the title may have, or `off` |
| `skip-title-rules` | none | [Title rules](#title-rules) not to run, separated by spaces, commas or newlines |
| `required-sections` | none | Level-two headings the body should have, one per line |
| `check-title`, `check-body` | `true` | Whether to run each check |
| `skip-bot-authors` | `true` | Whether to check nothing when the author's login ends in `[bot]` |
| `warn-plan-ids` | `false` | Whether to warn on a plan identifier such as `Phase 2` or `S3` in the title |
| `upload-findings` | `true` | Whether to upload the findings as an artifact, for the comment action |
| `artifact-name` | `pr-check-findings` | The artifact's name |
| `title`, `body`, `author` | the pull request's | What to check, for a workflow on another event |

## Posting the findings as a comment

The comment action posts the findings on the pull request as one comment: the errors, then the warnings. It edits the comment as the findings change and deletes it once there are none.

```yaml
name: PR checks comment
on:
  workflow_run:
    workflows: [PR checks]
    types: [completed]
permissions:
  actions: read
  pull-requests: write
jobs:
  comment:
    runs-on: ubuntu-latest
    steps:
      - uses: michen00/pr-checks/comment@<commit SHA> # vX.Y.Z
```

It runs in a workflow of its own because `workflow_run` takes the definition from the default branch, so the token that writes the comment never runs the pull request's code. Pin it by commit SHA even where tags are allowed, since it writes.

| Input | Default | Meaning |
| --- | --- | --- |
| `github-token` | the job's token | Needs `actions: read` and `pull-requests: write` |
| `artifact-name` | `pr-check-findings` | The check action's artifact |
| `marker` | `<!-- pr-checks:findings -->` | Hidden text that marks the action's own comment |
| `handoff` | `true` | Whether to end the comment with a prompt to hand to a coding agent |

## Development

```bash
make develop   # install the dependencies and the git hooks
make check     # tidy, run the pre-commit hooks, then the tests
make test      # run the tests with coverage
make help      # list every target
```

[CONTRIBUTING.md](CONTRIBUTING.md) covers branches, commits and pull requests, [RELEASING.md](RELEASING.md) covers making a release, and [SECURITY.md](SECURITY.md) covers reporting a vulnerability.

## License

[MIT](LICENSE)
