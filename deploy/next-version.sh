#!/bin/sh
# Print the version for this commit from conventional commit messages.
# fix raises the patch, feat raises the minor, and a breaking change raises the major.
# The first release, before any vX.Y.Z tag exists, is 1.0.0.
set -eu

root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$root"

last=$(git describe --tags --match 'v[0-9]*.[0-9]*.[0-9]*' --abbrev=0 2>/dev/null || true)
if [ -z "$last" ]; then
  printf '%s\n' '1.0.0'
  exit 0
fi

version=${last#v}
subjects=$(git log "${last}..HEAD" --format=%s || true)
bodies=$(git log "${last}..HEAD" --format=%b || true)
bump=none

if printf '%s\n' "$subjects" | grep -Eq '^[a-zA-Z]+(\([^)]+\))?!:' || printf '%s\n' "$bodies" | grep -q 'BREAKING CHANGE'; then
  bump=major
elif printf '%s\n' "$subjects" | grep -Eq '^feat(\([^)]+\))?:'; then
  bump=minor
elif printf '%s\n' "$subjects" | grep -Eq '^fix(\([^)]+\))?:'; then
  bump=patch
fi

major=$(printf '%s' "$version" | cut -d. -f1)
minor=$(printf '%s' "$version" | cut -d. -f2)
patch=$(printf '%s' "$version" | cut -d. -f3)
case "$bump" in
  major) major=$((major + 1)); minor=0; patch=0 ;;
  minor) minor=$((minor + 1)); patch=0 ;;
  patch) patch=$((patch + 1)) ;;
esac

printf '%s\n' "$major.$minor.$patch"
