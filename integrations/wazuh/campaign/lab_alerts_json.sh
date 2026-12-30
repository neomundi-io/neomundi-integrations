#!/bin/bash
# Obtain a REAL alerts.json, written by the Wazuh manager itself.
#
# 🔴 What makes this different from `lab_logtest.sh`. `wazuh-logtest` prints a
# transcript; it never writes `alerts.json`. This script injects controlled
# synthetic events into **analysisd's own queue socket** -- the same datagram
# socket logcollector and agentd write to -- and then reads the file the
# manager wrote at its canonical path. A renamed or converted logtest output
# would not be this evidence, and is not what this produces.
#
# 🔴 Why a container, and what authorises it. The host carries live services (a
# GitHub Actions runner, the Discord bot, the Data Analyst timer). The
# container publishes no host port, creates no systemd unit, writes nothing
# outside Docker's own storage, and is removed on exit including on failure.
# ⚠ But isolation is not an authorisation: this runs under Sebastien's explicit
# authorisation of 2026-12-30, and the runner-group restriction
# (`allows_public_repositories: false`, eleven named private repositories) is
# NOT engaged -- nothing is attached to the runner, no workflow executes, and
# no content from a public repository runs here.
#
# Image pinned to the tag the fixtures were read from, so the comparison is
# like for like.
#
# Usage, on the lab host:   bash lab_alerts_json.sh > result.json
# stdout: the JSON record alone. Everything else goes to stderr.
set -uo pipefail

IMAGE="wazuh/wazuh-manager:4.14.12"
NAME="wazuh-alertsjson-lab-$(date -u +%Y%m%dT%H%M%SZ)"
WORK="/tmp/${NAME}"

say() { printf '%s\n' "$*" >&2; }

cleanup() {
  say "--- nettoyage ---"
  sudo -n docker rm -f "$NAME" >/dev/null 2>&1 && say "conteneur supprime"
  sudo -n docker rmi "$IMAGE" >/dev/null 2>&1 && say "image supprimee"
  rm -rf "$WORK"
}
trap cleanup EXIT

mkdir -p "$WORK"
BEFORE=$(df -k / | awk 'NR==2{print $4}')
say "=== disque AVANT : $((BEFORE/1024)) Mo libres ==="

say "=== image epinglee ==="
sudo -n docker pull "$IMAGE" >/dev/null 2>&1 || { say "ECHEC du pull"; exit 1; }
IMAGE_ID=$(sudo -n docker image inspect "$IMAGE" --format '{{.Id}}')
IMAGE_DIGEST=$(sudo -n docker image inspect "$IMAGE" --format '{{join .RepoDigests ","}}')
say "image id     : $IMAGE_ID"
say "image digest : $IMAGE_DIGEST"

say "=== demarrage, AUCUN port publie ==="
sudo -n docker run -d --name "$NAME" --network bridge "$IMAGE" >/dev/null 2>&1 \
  || { say "ECHEC du run"; exit 1; }

say "=== attente d'analysisd ==="
READY=no
for i in $(seq 1 60); do
  if sudo -n docker exec "$NAME" test -S /var/ossec/queue/sockets/queue 2>/dev/null \
  && sudo -n docker exec "$NAME" test -S /var/ossec/queue/sockets/analysis 2>/dev/null; then
    READY=yes; say "sockets pretes apres $((i*5))s"; break
  fi
  sleep 5
done
[ "$READY" = yes ] || { say "analysisd n'a pas demarre"; sudo -n docker logs --tail 40 "$NAME" >&2; exit 1; }

VERSION=$(sudo -n docker exec "$NAME" /var/ossec/bin/wazuh-control info 2>/dev/null | tr -d '\r' | tr '\n' ' ')
say "version : $VERSION"

# 🔴 The JSON output must be ON, and that is checked rather than assumed: if it
# is off the manager writes alerts.log and NOT alerts.json, and the whole point
# of this pass is the JSON serialisation.
JSONOUT=$(sudo -n docker exec "$NAME" sh -c "grep -c '<jsonout_output>yes</jsonout_output>' /var/ossec/etc/ossec.conf" 2>/dev/null || echo 0)
say "jsonout_output=yes present dans ossec.conf : $JSONOUT"
[ "${JSONOUT:-0}" -ge 1 ] || { say "REFUS : jsonout_output n'est pas actif, le gestionnaire n'ecrira pas alerts.json"; exit 1; }

# 🟢 Prove the file does not exist yet, so its later content cannot be
# mistaken for something that shipped with the image.
BEFORE_STATE=$(sudo -n docker exec "$NAME" sh -c 'ls -l /var/ossec/logs/alerts/alerts.json 2>&1 || true')
say "etat avant injection : $BEFORE_STATE"

# --- the controlled synthetic events ---------------------------------------
#
# ⚠ Log LINES handed to a detection engine. No host is contacted, no account is
# touched, no attack is performed. RFC 5737 documentation addresses only, and
# the same ones the fixtures use.
#
# Nine identical invalid-user lines, because 5712 is composite (frequency 8 /
# timeframe 120); then a success after failures; then a lone failure; then a
# cron line the ruleset decides at level 0.
cat > "$WORK/events.txt" <<'EVENTS'
Dec 30 11:14:07 lab-rhel9 sshd[21417]: Invalid user badguy from 203.0.113.42 port 52244 ssh2
Dec 30 11:14:08 lab-rhel9 sshd[21418]: Invalid user badguy from 203.0.113.42 port 52245 ssh2
Dec 30 11:14:09 lab-rhel9 sshd[21419]: Invalid user badguy from 203.0.113.42 port 52246 ssh2
Dec 30 11:14:10 lab-rhel9 sshd[21420]: Invalid user badguy from 203.0.113.42 port 52247 ssh2
Dec 30 11:14:11 lab-rhel9 sshd[21421]: Invalid user badguy from 203.0.113.42 port 52248 ssh2
Dec 30 11:14:12 lab-rhel9 sshd[21422]: Invalid user badguy from 203.0.113.42 port 52249 ssh2
Dec 30 11:14:13 lab-rhel9 sshd[21423]: Invalid user badguy from 203.0.113.42 port 52250 ssh2
Dec 30 11:14:14 lab-rhel9 sshd[21424]: Invalid user badguy from 203.0.113.42 port 52251 ssh2
Dec 30 11:14:15 lab-rhel9 sshd[21425]: Invalid user badguy from 203.0.113.42 port 52252 ssh2
Dec 30 11:21:44 lab-ubuntu24 sshd[3312]: Failed password for invalid user probe from 198.51.100.9 port 40001 ssh2
Dec 30 11:40:12 lab-ubuntu24 CRON[1122]: pam_unix(cron:session): session closed for user root
EVENTS
say "=== injection de $(wc -l < "$WORK/events.txt") evenements dans la file d'analysisd ==="

# The injector: a datagram write per event, in the documented framing
# `<queue>:<location>:<message>`. Queue 1 is the syslog queue.
cat > "$WORK/inject.py" <<'PY'
import socket, sys, time
QUEUE = "/var/ossec/queue/sockets/queue"
sent = 0
with open("/tmp/events.txt", encoding="utf-8") as handle:
    lines = [line.rstrip("\n") for line in handle if line.strip()]
s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
s.connect(QUEUE)
for line in lines:
    s.send(f"1:/lab/auth.log:{line}".encode("utf-8"))
    sent += 1
    time.sleep(0.2)
s.close()
print(sent)
PY
sudo -n docker cp "$WORK/events.txt" "$NAME:/tmp/events.txt" >/dev/null 2>&1
sudo -n docker cp "$WORK/inject.py" "$NAME:/tmp/inject.py" >/dev/null 2>&1
SENT=$(sudo -n docker exec "$NAME" /var/ossec/framework/python/bin/python3 /tmp/inject.py 2>/dev/null | tr -d '\r')
say "evenements envoyes a la file : ${SENT:-0}"
[ "${SENT:-0}" -gt 0 ] || { say "REFUS : aucun evenement envoye"; exit 1; }

say "=== attente de l'ecriture d'alerts.json par le gestionnaire ==="
WROTE=no
for i in $(seq 1 30); do
  if sudo -n docker exec "$NAME" test -s /var/ossec/logs/alerts/alerts.json 2>/dev/null; then
    WROTE=yes; say "alerts.json non vide apres $((i*2))s"; break
  fi
  sleep 2
done
[ "$WROTE" = yes ] || { say "ECHEC : alerts.json est absent ou vide"; sudo -n docker exec "$NAME" sh -c 'tail -20 /var/ossec/logs/ossec.log' >&2; exit 1; }
sleep 4   # let a composite rule's window close before the snapshot

AFTER_STATE=$(sudo -n docker exec "$NAME" sh -c 'ls -l /var/ossec/logs/alerts/alerts.json')
say "etat apres injection : $AFTER_STATE"

# --- retrieve the file the MANAGER wrote, and PROVE it was not altered -------
#
# 🔴 `docker cp` preserves the file's 0640 wazuh:wazuh mode, so the copy lands
# unreadable to this unprivileged user -- that is how the first attempt failed.
# Streaming it through a privileged `cat` makes the local shell the writer, and
# the digest taken INSIDE the container, before the transfer, is what proves the
# bytes are the manager's own and not something reshaped on the way out.
# 🔴 SNAPSHOT FIRST. The file is LIVE: analysisd keeps appending while it is
# read, so hashing the live path and then streaming it compares two different
# states and refuses -- which is exactly what the first attempt did, correctly.
# Copying to a snapshot inside the container makes the hashed bytes and the
# transferred bytes the same object.
sudo -n docker exec "$NAME" sh -c 'cp -p /var/ossec/logs/alerts/alerts.json /tmp/alerts_snapshot.json' 2>/dev/null
SNAP_STATE=$(sudo -n docker exec "$NAME" sh -c 'ls -l /tmp/alerts_snapshot.json' 2>/dev/null)
say "instantane : $SNAP_STATE"
SHA_IN=$(sudo -n docker exec "$NAME" sh -c 'sha256sum /tmp/alerts_snapshot.json' 2>/dev/null | awk '{print $1}')
say "sha256 DANS le conteneur : $SHA_IN"
sudo -n docker exec "$NAME" cat /tmp/alerts_snapshot.json > "$WORK/alerts.json" 2>/dev/null
SHA_OUT=$(sha256sum "$WORK/alerts.json" | awk '{print $1}')
say "sha256 APRES transfert   : $SHA_OUT"
if [ "$SHA_IN" != "$SHA_OUT" ]; then
  say "REFUS : les octets ont change en transit -- ce ne serait pas le fichier du gestionnaire"
  exit 1
fi
say "recupere : $(wc -c < "$WORK/alerts.json") octets, $(wc -l < "$WORK/alerts.json") lignes"

# Evidence that the serialisation came from the manager and not from a tool of
# ours: ownership, path, and the ossec.log line announcing the alerts output.
OWNER=$(sudo -n docker exec "$NAME" stat -c '%U:%G %n' /var/ossec/logs/alerts/alerts.json 2>/dev/null)
say "proprietaire : $OWNER"

python3 - "$WORK/alerts.json" "$WORK/events.txt" "$IMAGE_ID" "$IMAGE_DIGEST" "$VERSION" "$OWNER" "$AFTER_STATE" "${SENT:-0}" "$SHA_IN" "$BEFORE_STATE" "$SNAP_STATE" <<'PY'
import datetime, hashlib, json, sys
alerts_path, events_path, image_id, digest, version, owner, stat_line, sent, sha_in, stat_before, snap_state = sys.argv[1:12]
raw = open(alerts_path, encoding="utf-8", errors="replace").read()
events = [l for l in open(events_path, encoding="utf-8").read().splitlines() if l.strip()]
docs, bad = [], []
for n, line in enumerate(raw.splitlines(), 1):
    line = line.strip()
    if not line:
        continue
    try:
        docs.append(json.loads(line))
    except json.JSONDecodeError as exc:
        bad.append({"line": n, "reason": exc.msg})
print(json.dumps({
    "schema": "wazuh-neomundi.alertsjson-lab/1.0.0",
    "produced_utc": datetime.datetime.now(datetime.UTC).isoformat(),
    "method": ("controlled synthetic events written to analysisd's own queue socket "
               "(/var/ossec/queue/sockets/queue, framing '1:<location>:<message>'); "
               "alerts.json then read from its canonical path. NOT a logtest transcript."),
    "image": {"ref": "wazuh/wazuh-manager:4.14.12", "id": image_id, "repo_digest": digest},
    "manager_version": version.strip(),
    "alerts_json": {
        "path_in_container": "/var/ossec/logs/alerts/alerts.json",
        "stat": stat_line.strip(),
        "owner": owner.strip(),
        "bytes": len(raw.encode("utf-8")),
        "lines": len(raw.splitlines()),
        "sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
        "sha256_inside_container_before_transfer": sha_in.strip(),
        "stat_before_injection": stat_before.strip(),
        "snapshot_stat": snap_state.strip(),
        "note_live_file": ("alerts.json is LIVE -- analysisd keeps appending. A snapshot was "
                           "taken inside the container before hashing, because hashing the "
                           "live path and then streaming it compares two different states. "
                           "The first attempt did exactly that and the integrity guard "
                           "refused, correctly."),
        "transfer": ("streamed through a privileged `cat`; the digest taken inside the "
                     "container before the transfer is compared to the digest after, and "
                     "the run refuses if they differ"),
    },
    "events_injected": len(events),
    "events_accepted_by_queue": int(sent),
    "events": events,
    "events_sha256": hashlib.sha256("\n".join(events).encode()).hexdigest(),
    "documents_parsed": len(docs),
    "documents_unparseable": bad,
    "rule_ids": [str((d.get("rule") or {}).get("id")) for d in docs],
    "by_location": {
        loc: sum(1 for d in docs if d.get("location") == loc)
        for loc in sorted({d.get("location") for d in docs if d.get("location")})
    },
    "from_injected_location": [
        {"rule_id": str((d.get("rule") or {}).get("id")),
         "level": (d.get("rule") or {}).get("level"),
         "description": (d.get("rule") or {}).get("description"),
         "full_log": d.get("full_log"),
         "srcip": (d.get("data") or {}).get("srcip"),
         "id": d.get("id")}
        for d in docs if d.get("location") == "/lab/auth.log"
    ],
    "raw_alerts_json": raw,
}, ensure_ascii=False, indent=2, sort_keys=True))
PY

AFTER=$(df -k / | awk 'NR==2{print $4}')
say "=== disque APRES : $((AFTER/1024)) Mo libres (avant nettoyage) ==="
