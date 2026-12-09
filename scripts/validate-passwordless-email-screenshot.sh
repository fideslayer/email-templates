#!/usr/bin/env bash
set -euo pipefail

root="$(git rev-parse --show-toplevel)"
template='passwordless-email.html'
metadata='evidence/passwordless-email.json'
base_ref="${GITHUB_BASE_REF:-main}"
base_remote="origin/$base_ref"

if ! git rev-parse --verify --quiet "refs/remotes/$base_remote" >/dev/null; then
  git fetch --no-tags origin "$base_ref:refs/remotes/$base_remote"
fi
base="$(git merge-base "$base_remote" HEAD)"

# The template is user-facing markup, so it is held to WCAG A/AA regardless of
# whether this change touched it.
python3 "$root/scripts/check-email-accessibility.py"

if ! git diff --quiet "$base" HEAD -- "$template"; then
  python3 "$root/scripts/render-passwordless-email-template.py" --verify
  if git diff --quiet "$base" HEAD -- "$metadata"; then
    printf '%s\n' "Passwordless email template changed without refreshed screenshot metadata."
    printf '%s\n' "Run: python3 scripts/render-passwordless-email-template.py"
    exit 1
  fi
fi
