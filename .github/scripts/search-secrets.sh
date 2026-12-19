#!/usr/bin/env bash
# Searches the history of the current branch for secrets. Usage: search-secrets.sh <gitleaks binary>
set -euo pipefail

gitleaks="$1"
log="$(mktemp)"
trap 'rm -f "$log"' EXIT

# By default git hides what a merge commit adds, so a secret could hide in a resolved conflict.
"$gitleaks" git . --redact --verbose --no-banner --no-color \
  --log-opts="--diff-merges=first-parent HEAD" 2>&1 | tee "$log"

# Gitleaks exits with 0 when git itself fails, having scanned nothing.
if grep --quiet " ERR " "$log"; then
  echo "Gitleaks could not read the history." >&2
  exit 1
fi
