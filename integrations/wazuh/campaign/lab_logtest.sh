#!/bin/bash
# Generate REAL Wazuh alerts with wazuh-logtest, in a throwaway container.
#
# 🔴 Why a container and not an installation. This runs on a host that carries
# live services (a GitHub runner, the Discord bot, the Data Analyst timer). A
# container publishes no host port, creates no systemd unit, writes nothing
# outside Docker's own storage, and is removed on exit -- including on failure,
# via the trap below. Nothing about any existing service is modified, and the
# image is removed too: leaving a gigabyte on somebody else's host is a change
# to it, however benign it looks.
#
# 🔴 Why wazuh-logtest. It is Wazuh's own documented tool for running the real
# decoders and the real rule engine over a controlled event, read-only on rules
# and agents, triggering no active response. It is the difference between "a
# document conforming to Wazuh's schema" and "a verdict Wazuh's engine actually
# produced".
#
# Image pinned to 4.14.12 -- the same tag the fixtures' schema and ruleset were
# read from, so the two passes are comparable.
#
# Usage, on the lab host, with parse_logtest.py beside it:
#     bash lab_logtest.sh > result.json
#
# Everything informational goes to stderr; stdout carries the JSON alone.
set -uo pipefail

IMAGE="wazuh/wazuh-manager:4.14.12"
NAME="wazuh-logtest-lab-$(date -u +%Y%m%dT%H%M%SZ)"
HERE=$(cd "$(dirname "$0")" && pwd)
PARSER="$HERE/parse_logtest.py"
LOG="/tmp/${NAME}.log"
EVENTS="/tmp/${NAME}.events"

say() { printf '%s\n' "$*" >&2; }

cleanup() {
  say "--- nettoyage ---"
  sudo -n docker rm -f "$NAME" >/dev/null 2>&1 && say "conteneur supprime"
  sudo -n docker rmi "$IMAGE" >/dev/null 2>&1 && say "image supprimee"
  rm -f "$LOG" "$EVENTS"
}
trap cleanup EXIT

test -f "$PARSER" || { say "parse_logtest.py manquant a cote de ce script"; exit 2; }

BEFORE=$(df -k / | awk 'NR==2{print $4}')
say "=== disque AVANT : $((BEFORE/1024)) Mo libres ==="

say "=== tirage de l'image, epinglee ==="
sudo -n docker pull "$IMAGE" >/dev/null 2>&1 || { say "ECHEC du pull"; exit 1; }
say "image: $(sudo -n docker image inspect "$IMAGE" --format '{{.Id}}' 2>/dev/null)"

say "=== demarrage, AUCUN port publie ==="
# No -p at all: the manager listens only inside its own network namespace.
sudo -n docker run -d --name "$NAME" --network bridge "$IMAGE" >/dev/null 2>&1 \
  || { say "ECHEC du run"; exit 1; }

say "=== attente d'analysisd ==="
READY=no
for i in $(seq 1 60); do
  if sudo -n docker exec "$NAME" test -S /var/ossec/queue/sockets/analysis 2>/dev/null; then
    READY=yes; say "analysisd pret apres $((i*10))s"; break
  fi
  sleep 10
done
if [ "$READY" != yes ]; then
  say "analysisd n'a pas demarre"
  sudo -n docker logs --tail 30 "$NAME" >&2 2>&1
  exit 1
fi
say "version dans le conteneur: $(sudo -n docker exec "$NAME" /var/ossec/bin/wazuh-control info 2>/dev/null | tr -d '\r' | tr '\n' ' ')"

# --- the controlled benign events ------------------------------------------
#
# ⚠ Benign by construction: these are LOG LINES handed to a test harness. No
# host is contacted, no account is touched, no attack is performed. The
# addresses are RFC 5737 documentation addresses, the same ones the fixtures
# use, so the two passes compare field by field.
#
# Nine identical invalid-user lines, because rule 5712 is a composite rule
# (frequency 8 / timeframe 120): one line can only ever fire 5710.
: > "$EVENTS"
for _ in $(seq 1 9); do
  printf '%s\n' "Dec 30 11:14:07 lab-rhel9 sshd[21417]: Invalid user badguy from 203.0.113.42 port 52244 ssh2" >> "$EVENTS"
done
printf '%s\n' "Dec 30 11:33:02 lab-rhel9 sshd[21655]: Accepted password for badguy from 203.0.113.42 port 52301 ssh2" >> "$EVENTS"
printf '%s\n' "Dec 30 11:21:44 lab-ubuntu24 sshd[3312]: Failed password for invalid user probe from 198.51.100.9 port 40001 ssh2" >> "$EVENTS"
printf '%s\n' "Dec 30 11:40:12 lab-ubuntu24 CRON[1122]: pam_unix(cron:session): session closed for user root" >> "$EVENTS"

say "=== wazuh-logtest sur $(wc -l < "$EVENTS") evenements controles ==="
sudo -n docker exec -i "$NAME" /var/ossec/bin/wazuh-logtest -v < "$EVENTS" > "$LOG" 2>&1
RC=$?
say "wazuh-logtest a rendu $RC, $(wc -c < "$LOG") octets"

python3 "$PARSER" "$LOG" "$EVENTS"

AFTER=$(df -k / | awk 'NR==2{print $4}')
say "=== disque APRES : $((AFTER/1024)) Mo libres (delta $(( (AFTER-BEFORE)/1024 )) Mo, avant nettoyage) ==="
exit "$RC"
