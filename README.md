# pr-checks

[![Build Status](https://img.shields.io/github/actions/workflow/status/michen00/pr-checks/CI.yml?branch=main&style=plastic)](https://github.com/michen00/pr-checks/actions/workflows/CI.yml)
[![Coverage](https://img.shields.io/codecov/c/github/michen00/pr-checks?style=plastic)](https://codecov.io/gh/michen00/pr-checks)
[![Release](https://img.shields.io/github/v/release/michen00/pr-checks?style=plastic)](https://github.com/michen00/pr-checks/releases)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen?style=plastic)](CONTRIBUTING.md)
[![License](https://img.shields.io/github/license/michen00/pr-checks?style=plastic)](LICENSE)

Two GitHub Actions that check a pull request's title and description while the pull request is open. The check action fails a title that breaks the rules for a commit subject, and reports text that a description's template left behind. The comment action posts what the check found as one comment on the pull request.

## What it does

Each time it runs on a pull request, the check action:

- checks the **title** for [Conventional Commit](https://www.conventionalcommits.org/) form, at most 50 characters, no final period and a lowercase first word, and warns on a first word that may not be imperative;
- checks the **description** for an unfilled `<placeholder>`, a TBD or TODO, a section your template requires that the author left out, and a code block that names no language;
- fails the check on an error, and reports a warning as an annotation that does not fail it.

The comment action then posts the findings as one comment on the pull request. It edits that comment as the findings change, deletes it once none are left, and ends it with a prompt to hand to a coding agent.

For a pull request titled `feat(upload): Added retries to the uploader.` with this description, in a repository whose template requires Summary and Testing:

````markdown
## Summary

<one sentence naming the change>

Retry a failed upload twice before giving up.

```
make test
```
````

the check fails, and the comment reads:

<!-- markdownlint-disable MD036 -->

> ### Why the checks failed
>
> **These block the merge.** Fix each one; the checks run again on the next push or edit.
>
> **body**
>
> - a fenced code block has no language tag — add one, using text when the block is not code
>
> **title**
>
> - title: must not end with a period
> - title: subject must start lowercase ('Added'); if that word is a name or an acronym, open on another word
>
> ### Advisory findings
>
> **These do not block.** Each takes a judgment, so the decision is yours, and leaving one as it is can be the right answer.
>
> **body**
>
> - missing template section '## Testing' — add it unless the change is too small to need one
> - unfilled template placeholder &lt;one sentence naming the change&gt; — replace it with the real value, or delete the line
>
> **title**
>
> - title: subject may not be imperative ('Added')
>
> <details>
> <summary>Hand these to a coding agent</summary>
>
> ```text
> The PR checks on owner/name#7 left findings in a comment. Read them with:
>   gh pr view 7 --repo owner/name --comments
> Fix every finding under the heading that says why the checks failed.
> For each advisory finding, decide whether it is worth acting on, fix
> the ones that are, and reply on the pull request saying which you
> rejected and why.
> ```
>
> </details>

<!-- markdownlint-enable MD036 -->

## Why

**The title becomes the commit subject.** A squash merge adds a pull request to `main` as one commit, and GitHub fills in that commit's subject from the pull request's title: always for a pull request with more than one commit, and for one with a single commit too when the repository's squash setting says so. Once merged, the subject cannot change without rewriting `main`. A title such as `Fixed the uploader.` looks acceptable in the list of open pull requests, yet it fails three title rules: it has no type, it opens on a capital, and it ends with a period. Its first word also draws the `imperative` warning. A reviewer reads a title for what the change does, not for its length or the mood of its first verb.

**Authors leave template text in place.** A pull request template asks for the same sections every time. An author in a hurry, or a coding agent filling the template in, can leave `<describe the change>` in place, write TBD under Testing, or delete a section the template asks for. A reviewer can miss each of these; the check reports each one.

**The author has to see each finding.** An annotation appears on the Checks tab, which an author may not open. The comment puts the findings in the pull request's conversation, where the author already reads.

**A comment needs a write token, which a pull request's run must not hold.** A fork's pull request runs with a read-only token, so the check cannot comment on it. The usual alternative, `pull_request_target`, gives a write token to a run that the pull request starts. GitHub blocks `pull_request_target` by default in public repositories from 2026-12-02, unless an Actions policy allows it ([GitHub changelog](https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/)). Here the check uploads its findings as an artifact, and the comment runs in a workflow of its own on `workflow_run`, which GitHub takes from your default branch. The job that holds the write token runs only your default branch's workflow file and the action commit you pinned, and reads the findings as text.

## Quickstart

Two workflow files: the first checks each pull request, and the second posts the findings as a comment. The first file works without the second. [Step 3](#3-pin-a-release) says what replaces `<commit SHA> # vX.Y.Z` in both.

### 1. Check each pull request

Save as `.github/workflows/pr-checks.yml`:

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
    timeout-minutes: 10
    steps:
      - uses: michen00/pr-checks@<commit SHA> # vX.Y.Z
        with:
          # The level-two headings of your pull request template; leave it out to
          # require none.
          required-sections: |
            Summary
            Testing
```

### 2. Post the findings as a comment

Save as `.github/workflows/pr-checks-comment.yml`. GitHub runs a `workflow_run` workflow only from the default branch, so it starts once this file is merged there.

```yaml
name: PR checks comment

on:
  workflow_run:
    workflows: [PR checks]
    types: [completed]

permissions:
  actions: read
  pull-requests: write

concurrency:
  group: >-
    pr-checks-comment-${{ github.event.workflow_run.head_repository.full_name }}-${{
    github.event.workflow_run.head_branch }}
  cancel-in-progress: false

jobs:
  comment:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: michen00/pr-checks/comment@<commit SHA> # vX.Y.Z
```

### 3. Pin a release

Replace `vX.Y.Z` in both files with a release from [Releases](https://github.com/michen00/pr-checks/releases), and `<commit SHA>` with the commit its tag points at, which this command prints:

```sh
gh api repos/michen00/pr-checks/commits/vX.Y.Z --jq .sha
```

Both actions come from the same commit. Dependabot's `github-actions` ecosystem moves a pinned commit and its version comment together. Every `vX.Y.Z` tag is signed, and a ruleset keeps it from moving once published; [RELEASING.md](RELEASING.md#verifying-a-release) shows how to verify one. Where your Actions policy allows tags, `michen00/pr-checks@v0` follows each 0.y.z release. Pin the comment action by commit even then, because it writes.

### Why each setting is there

- **`types: [opened, edited, synchronize, reopened]`.** `edited` runs the check again when the title or description changes. The default types for `pull_request` leave it out, so without it a corrected title would keep its failed check until the next push.
- **`contents: read`.** The check action needs no write scope: it checks out nothing, and uploading the findings artifact needs no permission.
- **`workflows: [PR checks]`.** `workflow_run` matches the `name:` of the first workflow, not its file name. Rename one and rename the other.
- **`actions: read` and `pull-requests: write`.** The first downloads the findings artifact from the run that finished; the second writes the comment.
- **`concurrency`.** The comment action reads the comment and then writes it, so two runs for one branch must not overlap. `cancel-in-progress: false` lets each run finish.
- **No `if:` on the comment job.** It runs however the check ended, because the comment is most useful after a failed check. A run whose commit is the head of no open pull request writes nothing.

### Common settings

Each goes under `with:` on the check action, except the last. [Inputs](#inputs) lists every setting.

| To | Set |
| --- | --- |
| Check titles that are not Conventional Commits | `skip-title-rules: conventional`, and add `lowercase` when your titles open on a capital, as `Add retries to the uploader` does |
| Allow longer titles | `max-length: 72`, or `max-length: off` |
| Check only the title, or only the description | `check-body: 'false'`, or `check-title: 'false'` |
| Check Dependabot's and other bots' pull requests too | `skip-bot-authors: 'false'` |
| Warn on a plan identifier such as `Phase 2` or `S3` in the title | `warn-plan-ids: 'true'`; it also matches names such as Amazon S3 |
| Leave the coding-agent prompt out of the comment | `handoff: 'false'`, on the comment action |

## What it checks

A pull request whose author's login ends in `[bot]`, such as Dependabot's, is not checked unless `skip-bot-authors` is `false`.

### Title rules

| Rule | Finding | What breaks it |
| --- | --- | --- |
| `conventional` | error | A title not in the form `type(scope): description`, where the type is one of `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore` and `revert`, and the scope and a `!` before the colon are optional |
| `length` | error | More characters than `max-length` allows |
| `period` | error | A period at the end |
| `lowercase` | error | A capital letter at the start of the first word of the title's description |
| `imperative` | warning | A first word that may not be imperative, such as `added` or `adding` |

A title's description is the part after a `word(scope):` prefix, or the whole title when there is none, and its first word is read past a leading ticket key such as `[PLT-12]`. Each rule runs whatever the others find, so a title with no prefix is still checked for its length and its final period. `skip-title-rules` turns rules off by name.

### Description rules

The `body` check reads the pull request's description, which GitHub's API calls its body.

- **A fenced code block with no language tag** is an error, because the author can always add one: `text` fits a block that is not code.
- **A missing section** is a warning: a level-two heading named in `required-sections` that the description does not have. A small change may not need every section.
- **An unfilled placeholder** such as `<describe the change>`, **a TBD or TODO marker**, and **a markdownlint directive comment** are warnings. Text inside code blocks and code spans is not searched, so a token quoted as an example is not reported.

## Inputs

### Check action

| Input | Default | Meaning |
| --- | --- | --- |
| `max-length` | `50` | The most characters the title may have, or `off` |
| `skip-title-rules` | none | [Title rules](#title-rules) not to run, separated by spaces, commas or newlines |
| `required-sections` | none | Level-two headings the description should have, one per line |
| `check-title`, `check-body` | `true` | Whether to run each check |
| `skip-bot-authors` | `true` | Whether to check nothing when the author's login ends in `[bot]` |
| `warn-plan-ids` | `false` | Whether to warn on a plan identifier such as `Phase 2` or `S3` in the title |
| `upload-findings` | `true` | Whether to upload the findings as an artifact, for the comment action |
| `artifact-name` | `pr-check-findings` | The artifact's name |
| `title`, `body`, `author` | the pull request's | What to check, for a workflow on another event |

### Comment action

| Input | Default | Meaning |
| --- | --- | --- |
| `github-token` | the job's token | Needs `actions: read` and `pull-requests: write` |
| `artifact-name` | `pr-check-findings` | The check action's artifact |
| `marker` | `<!-- pr-checks:findings -->` | An HTML comment that the action's own comment starts with |
| `handoff` | `true` | Whether to end the comment with a prompt to hand to a coding agent |

## Compared with action-semantic-pull-request

[amannn/action-semantic-pull-request](https://github.com/amannn/action-semantic-pull-request) also checks a pull request's title. Verified on 2026-12-04 against its v6.1.4 README and `action.yml`; later versions may differ.

| | pr-checks | action-semantic-pull-request |
| --- | --- | --- |
| Title form | Conventional Commit, with the fixed list of types in [Title rules](#title-rules) | Conventional Commit, with your own types and scopes, a required or disallowed scope, and a `[WIP]` prefix |
| Other title rules | At most `max-length` characters, no final period, a lowercase first word, and a warning on a word that may not be imperative; each can be skipped by name | A regular expression over the subject (`subjectPattern`) |
| Description | Required sections, leftover placeholders, TBD and TODO, markdownlint directives, and code blocks with no language | Not checked |
| Reporting | Annotations, and one comment from a `workflow_run` workflow, which works for pull requests from forks without `pull_request_target` | A failed check; its README posts the error with a separate comment action under `pull_request_target` |
| Runtime | A composite action that runs Python 3.12 or later from the runner, through uv | A Node 24 action |

When your titles use types or scopes of your own, action-semantic-pull-request checks them and pr-checks cannot: its list of types is fixed, and skipping `conventional` drops the type check entirely. The two can run side by side, with `check-title: 'false'` on pr-checks.

## How it runs

The check action checks out nothing. It sets up uv with `astral-sh/setup-uv`, which also puts uv on the job's `PATH` for later steps, installs the dependencies its `uv.lock` pins, checking each hash, and runs the checks on the runner's own `python3`, which must be 3.12 or later; [`pr-checks.yml`](.github/workflows/pr-checks.yml) lists the runners CI tests it on. Unless `upload-findings` is `false`, it uploads the findings as an artifact kept for one day.

The comment action downloads that artifact from the run that finished, asks the API for the open pull request whose head is that run's commit, and creates, edits or deletes one comment: the one a bot wrote that starts with `marker`. It escapes HTML and Markdown syntax in each finding and breaks each `@` mention, `#` reference and web address, so a finding adds no HTML or link and notifies no one. A comment longer than GitHub allows, 65,536 characters, is cut, with a note that the job log and the artifact hold every finding.

[SECURITY.md](SECURITY.md) says what each action reads and writes, the properties every workflow here must keep, and how to report a vulnerability.

## Documentation [![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/michen00/pr-checks)

- [Releases](https://github.com/michen00/pr-checks/releases): each version's notes
- [CHANGELOG.md](CHANGELOG.md): every release's changes, grouped by Conventional Commit type
- [SECURITY.md](SECURITY.md): supported versions, reporting a vulnerability privately, and what the actions read and write
- [CONTRIBUTING.md](CONTRIBUTING.md): setup, branches and commits, and what to run before opening a pull request
- [RELEASING.md](RELEASING.md): how a release is tagged, signed and published, and how to verify a tag
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md): the Contributor Covenant 3.0
