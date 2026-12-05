# pr-checks

[![Build Status](https://img.shields.io/github/actions/workflow/status/michen00/pr-checks/CI.yml?branch=main&style=plastic)](https://github.com/michen00/pr-checks/actions/workflows/CI.yml)
[![Coverage](https://img.shields.io/codecov/c/github/michen00/pr-checks?style=plastic)](https://codecov.io/gh/michen00/pr-checks)
[![Release](https://img.shields.io/github/v/release/michen00/pr-checks?style=plastic)](https://github.com/michen00/pr-checks/releases)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen?style=plastic)](CONTRIBUTING.md)
[![License](https://img.shields.io/github/license/michen00/pr-checks?style=plastic)](LICENSE)

A GitHub Action that checks a pull request's title and description before the pull request merges.

A squash merge makes the title the subject of the commit on `main`, so the action holds the title to the rules for a commit subject: [Conventional Commit](https://www.conventionalcommits.org/) form, at most 50 characters, no trailing period and a lowercase first word. It checks the description for what a template leaves behind: an unfilled `<placeholder>`, a TBD, a section the repository asks for and the author left out. A second action posts the findings on the pull request as one comment, edits that comment as the findings change, and deletes it once there are none.

Given the title `feat(upload): Added retries to the uploader.`, the step fails with:

```text
warning: title: subject may not be imperative ('Added')
error: title: must not end with a period
error: title: subject must start lowercase ('Added'); if that word is a name or an acronym, open on another word
```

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

## Documentation [![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/michen00/pr-checks)

- [Releases](https://github.com/michen00/pr-checks/releases): each version's notes
- [CHANGELOG.md](CHANGELOG.md): every release's changes, grouped by Conventional Commit type
- [SECURITY.md](SECURITY.md): supported versions, reporting a vulnerability privately, and what the actions read and write
- [CONTRIBUTING.md](CONTRIBUTING.md): setup, branches and commits, and what to run before opening a pull request
- [RELEASING.md](RELEASING.md): how a release is tagged, signed and published, and how to verify a tag
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md): the Contributor Covenant 3.0
