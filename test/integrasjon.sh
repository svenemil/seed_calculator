#!/usr/bin/env bash
# Starter en egen, midlertidig installasjon, sjekker den, og sletter alt etterpå.
#   ./test/integrasjon.sh            # hele testen
#   BEHOLD=1 ./test/integrasjon.sh   # la installasjonen stå etterpå
set -euo pipefail
# Ikke «kommando | grep -q»: grep slutter ved første treff, kommandoen får SIGPIPE,
# og med pipefail feiler sjekken av og til. Les utskriften inn først, sammenlign med [[ ]].
cd "$(dirname "$0")/.."
export ENVFIL=test/test.env
set -a; source "$ENVFIL"; set +a
URL="http://127.0.0.1:${SEED_PORT}"

dc() { docker compose -p seed-calculator-test --env-file "$ENVFIL" -f docker-compose.yml -f docker-compose.bygg.yml "$@"; }
rydd() { [[ -n "${BEHOLD:-}" ]] || dc down -v --remove-orphans >/dev/null 2>&1 || true; }
trap rydd EXIT
steg() { printf '\n== %s ==\n' "$*"; }
feil() { echo "FEIL: $*" >&2; dc logs app | tail -30 >&2; exit 1; }

steg "Enhetstester"
python3 -m pytest -q test

steg "Starter stacken"
dc up -d --build --wait --wait-timeout 120

steg "Versjonen står i loggen"
[[ $(dc logs app) == *"Startet (Seed calculator "* ]] || feil "fant ikke versjonslinjen i loggen"

steg "Eksempelet fra PDF-en gir 12,037"
svar=$(curl -fsS -X POST "$URL/api/calculate" -H 'Content-Type: application/json' -d '{"n":65,"i":20,"d":3,"f":1}')
[[ $svar == *'"value":"12.037"'* ]] || feil "uventet svar: $svar"

steg "Nettsiden svarer"
side=$(curl -fsS "$URL/")
[[ $side == *"Seed calculator"* ]] || feil "nettsiden mangler tittel"

steg "Lagrer input"
curl -fsS -X POST "$URL/api/inputs" -H 'Content-Type: application/json' \
  -d '{"name":"Integrasjonstest","n":65,"i":20,"d":3,"f":16.25}' >/dev/null

steg "Som Restart i Dockge: data overlever"
dc restart app
dc up -d --wait --wait-timeout 60
[[ $(curl -fsS "$URL/api/inputs") == *"Integrasjonstest"* ]] || feil "lagret input forsvant ved Restart"

steg "Som Update i Dockge: containeren lages på nytt, data overlever"
dc up -d --force-recreate --no-deps --wait --wait-timeout 60 app
[[ $(curl -fsS "$URL/api/inputs") == *"Integrasjonstest"* ]] || feil "lagret input forsvant ved Update"

steg "Alt OK"
