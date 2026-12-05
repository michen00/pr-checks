## Summary

This PR prepares release `@RELEASE_TAG@`. It stamps the release into `CHANGELOG.md` as its own section, sets the package version in `pyproject.toml` and `uv.lock`, and keeps the README's `michen00/pr-checks@vN` pin on the release's major tag.

Merge it with its title as the commit's subject: Release Tag reads the version from that subject and checks it against `pyproject.toml`. The merge tags nothing until `make release-approve` approves the Release Tag run waiting on the `release` environment. That run then pushes the signed tag `@RELEASE_TAG@`, moves the major tag to the same commit and publishes the GitHub release.

Release PR rebuilds this branch on each push to `main`, so the PR stays current without help. Its `do not catch up` label keeps `pr-catchup.yml` from also merging `main` into the branch, a merge the rebuild would discard.

## What ships

@RELEASE_NOTES@

## Testing

- [x] Release PR ran the test suite on these files before opening this PR
- [ ] CI is green. Release PR opens this PR as the App when it can, and the App's pull requests start their checks. If none have started, the default token opened this PR: close and reopen it to start them. Closing it tags nothing, because Release Tag runs only when the release commit lands on `main`.
