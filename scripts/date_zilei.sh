#!/usr/bin/env bash
# Pune în _site datele de zi cu zi (meniuri, schi) de pe ramura redactie-stare, ca paginile
# să le citească de pe valceaclar.ro. Dacă lipsesc, pagina arată mesajul ei de rezervă.
set -euo pipefail
git fetch -q --depth=1 origin redactie-stare
mkdir -p _site/date
for nume in meniuri schi; do
  if git show "FETCH_HEAD:${nume}.json" > "/tmp/${nume}.json"; then
    python3 -c 'import json,sys; json.load(open(sys.argv[1], encoding="utf-8"))' "/tmp/${nume}.json"
    cp "/tmp/${nume}.json" "_site/date/${nume}.json"
  else
    echo "::warning::${nume}.json lipsește de pe redactie-stare."
  fi
done
