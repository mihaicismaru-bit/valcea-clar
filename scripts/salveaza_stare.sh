#!/usr/bin/env bash
# Salvează ramura redactie-stare dintr-un worktree; reia de câteva ori dacă
# alt workflow (colectare, redacție) a urcat între timp.
set -euo pipefail
cd "$1"
git add -A
if git diff --cached --quiet; then
  echo 'Nimic nou de salvat.'
  exit 0
fi
git -c user.name='valcea-clar-bot' -c user.email='valcea-clar-bot@users.noreply.github.com' \
  commit -q -m "$2: $(date -u +%Y-%m-%dT%H:%MZ)"
for i in 1 2 3 4 5 6; do
  if git push -q origin HEAD:redactie-stare; then exit 0; fi
  sleep $((i * 4))
  # La conflict pe același fișier păstrăm varianta acestei rulări (-X theirs = commitul nostru reaplicat).
  git -c user.name='valcea-clar-bot' -c user.email='valcea-clar-bot@users.noreply.github.com' \
    pull -q --rebase -X theirs origin redactie-stare
done
echo 'Nu am putut salva starea.' >&2
exit 1
