#!/usr/bin/env bash
# Publish the built site in dist/ to the gh-pages branch.
#
# The branch is rewritten as a single commit on every deploy so that the
# ~85 MB of page images do not accumulate in the repository history.
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
remote=${REMOTE:-origin}
branch=${BRANCH:-gh-pages}

if [ ! -f "$root/dist/index.html" ]; then
  echo "dist/index.html not found; run 'make build' first" >&2
  exit 1
fi

if ! grep -q 'href="/[^"]*/"' "$root/dist/index.html"; then
  echo "warning: dist/ may not have been built with SITE_BASE" >&2
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

git -C "$work" init -q
git -C "$work" checkout -q -b "$branch"
cp -R "$root/dist/." "$work/"
git -C "$work" add -A
git -C "$work" \
  -c user.name="$(git -C "$root" config user.name)" \
  -c user.email="$(git -C "$root" config user.email)" \
  commit -q -m "deploy: publish site ($(date -u +%Y-%m-%dT%H:%MZ))"

git -C "$work" push -q --force "$(git -C "$root" remote get-url "$remote")" "$branch"
echo "pushed dist/ to $branch"
