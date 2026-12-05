#!/bin/sh
# Render the release PR's body: the template with the tag filled in, and the
# release's CHANGELOG.md section in place of the @RELEASE_NOTES@ line.
#
# Usage: render-pr-body.sh <vX.Y.Z> [template] [changelog]
#
# Defaults to .github/release-pr-body.md and CHANGELOG.md. Exits 2 on bad
# arguments and 3 when the changelog has no section for the release, so Release
# PR fails rather than open a pull request that does not say what it releases.

set -eu

usage() {
  echo "Usage: $0 <vX.Y.Z> [template] [changelog]" >&2
  exit 2
}

if [ "$#" -lt 1 ] || [ "$#" -gt 3 ]; then
  usage
fi

parse_version="$(dirname "$0")/parse-version.sh"
if ! tag="$("$parse_version" "$1" --require-v)"; then
  usage
fi
template="${2:-.github/release-pr-body.md}"
changelog="${3:-CHANGELOG.md}"

for file in "$template" "$changelog"; do
  if [ ! -f "$file" ]; then
    echo "Error: file not found: $file" >&2
    exit 2
  fi
done

# The section runs from its "## [X.Y.Z]" heading to the next level-two heading.
# The heading itself is left out, because the pull request's title names the
# release, and so are blank lines before the first entry; command substitution
# drops those after the last.
notes="$(
  awk -v heading="## [${tag#v}]" '
    index($0, heading) == 1 { found = 1; next }
    found && /^## / { exit }
    found { print }
  ' "$changelog" | sed '/./,$!d'
)"

if [ -z "$notes" ]; then
  echo "Error: $changelog has no section for $tag" >&2
  exit 3
fi

# ENVIRON rather than -v, which would read a backslash in the notes as an escape.
NOTES="$notes" TAG="$tag" awk '
  $0 == "@RELEASE_NOTES@" { print ENVIRON["NOTES"]; next }
  { gsub(/@RELEASE_TAG@/, ENVIRON["TAG"]); print }
' "$template"
