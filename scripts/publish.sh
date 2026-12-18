#!/usr/bin/env bash
# Refresh a clean copy of the portfolio without staging local work.
set -euo pipefail
cd "$(dirname "$0")/.."
remote=https://github.com/whimsyman/justloofy-home.git
if [[ "$(git remote get-url origin)" != "$remote" || "$(git remote get-url --push origin)" != "$remote" ]]; then
  echo "Expected the justloofy-home repository." >&2
  exit 1
fi
if [[ $# -gt 1 || ( $# -eq 1 && $1 != --check ) ]]; then
  echo "Usage: scripts/publish.sh [--check]" >&2
  exit 2
fi

export GIT_TERMINAL_PROMPT=0
git fetch --quiet --no-tags origin refs/heads/main:refs/remotes/origin/main
base=$(git rev-parse origin/main)
temp=$(mktemp -d)
cleanup() {
  git worktree remove --force "$temp/site" || true
  rmdir "$temp" || true
}
git worktree add --quiet --detach "$temp/site" "$base"
trap cleanup EXIT

(
  cd "$temp/site"
  run=(uv run --python 3.13 --with-requirements scripts/requirements.txt)
  "${run[@]}" -m unittest discover -s tests
  "${run[@]}" -m scripts.refresh --channel chrome
  git add -A -- index.html 'assets/previews/*.webp'
  if git diff --cached --quiet; then
    echo "Gallery is up to date."
    exit 0
  fi
  git diff --cached --check
  git diff --cached --stat
  if [[ ${1:-} == --check ]]; then exit 0; fi
  git commit -m 'Refresh live projects and site previews'
  git -c credential.helper= -c 'credential.helper=!gh auth git-credential' push origin HEAD:refs/heads/main

  revision=$(git rev-parse --short HEAD)
  for attempt in {1..36}; do
    sleep 5
    if curl -fsSL --max-time 10 "https://justloofy.dev/?build=$revision-$attempt" | cmp -s - index.html; then
      echo "Published $revision at https://justloofy.dev/"
      exit 0
    fi
  done
  echo "Pushed $revision but could not yet verify GitHub Pages." >&2
  exit 1
)

# Follow the new commit only when the local branch was already in sync.
if [[ "$(git branch --show-current)" == main && "$(git rev-parse HEAD)" == "$base" &&
      "$(git rev-parse origin/main)" != "$base" && -z "$(git status --porcelain --untracked-files=no)" ]]; then
  git merge --ff-only origin/main
fi
