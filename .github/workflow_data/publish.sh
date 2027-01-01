#!/usr/bin/env bash
# F95Checker Enhanced: release made by a push with "[release]" in its message (see build.yml)
#   publish.sh check           stops before the builds if the version of common/meta.py cannot be released
#   publish.sh create <folder> creates the release with the zips of the folder, all at once
set -euo pipefail

stop() { echo "::error::$1"; exit 1; }

version=$(sed -n 's/^version = "\([^"]*\)".*/\1/p' ./common/meta.py)
[ -n "$version" ] || stop "No version in common/meta.py"
[ "$(head -n 1 ./CHANGELOG.md | tr -d '\r')" = "## $version" ] || stop "CHANGELOG.md does not start with ## $version"
# An existing version is never touched, unless it was made by this very commit (job run again)
tags=$(git ls-remote origin "refs/tags/$version" "refs/tags/$version^{}")
tagged=$(echo "$tags" | tail -n 1 | cut -f 1)
[ -z "$tagged" ] || [ "$tagged" = "$GITHUB_SHA" ] || stop "$version is already released: raise the version in common/meta.py"
[ "$1" = "create" ] || { echo "$version can be released"; exit 0; }

zips=("$2"/*.zip)
printf 'Zip: %s\n' "${zips[@]}"
# macOS can be missing (no runner available at GitHub): "Re-run failed jobs" adds it later
for needed in Windows Linux Source; do
  compgen -G "$2/*-$needed.zip" > /dev/null || stop "No $needed zip: nothing is published. Use \"Re-run failed jobs\""
done
if [ -z "$tagged" ]; then
  # gh uploads the zips to a draft, then publishes it: nobody sees a release without its files
  gh release create "$version" "${zips[@]}" --repo "$GITHUB_REPOSITORY" --target "$GITHUB_SHA" \
    --title "F95Checker Enhanced ${version##*.} ($version)" --notes "" --latest
else
  present=$(gh release view "$version" --repo "$GITHUB_REPOSITORY" --json assets --jq '.assets[].name')
  for zip in "${zips[@]}"; do
    grep -qxF "$(basename "$zip")" <<< "$present" || gh release upload "$version" "$zip" --repo "$GITHUB_REPOSITORY"
  done
fi
echo "RELEASE_TAG=$version" >> "$GITHUB_ENV"
