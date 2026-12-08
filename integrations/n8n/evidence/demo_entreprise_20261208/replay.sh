#!/bin/sh
# Replay the enterprise demo end to end, from integrations/n8n:
#
#   sh evidence/demo_entreprise_20261208/replay.sh <empty-work-dir>
#
# Needs: docker, node >= 20.19, npm, python3. No NeoMundi key, no paid model,
# no socket to NeoMundi (Submit is off in every NeoMundi node). Data is
# synthetic. Writes ONLY under <empty-work-dir>, plus a docker network,
# a container and a volume, all named `neodemo*`, removed by the last line.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
PKG=$(cd "$HERE/../.." && pwd)
WORK=$(mkdir -p "$1" && cd "$1" && pwd)
N8N_IMAGE=docker.n8n.io/n8nio/n8n:2.50.5
MODEL=qwen2.5:0.5b

# 1. Build and pack the node from source (it is not on npm).
( cd "$PKG" && npm install --no-audit --no-fund >/dev/null && npm run build >/dev/null \
  && npm pack --pack-destination "$WORK" >/dev/null )
sha256sum "$WORK"/n8n-nodes-neomundi-*.tgz

# 2. A local model server on a private docker network.
docker network create neodemo >/dev/null 2>&1 || true
docker run -d --name neodemo-ollama --network neodemo --network-alias ollama \
  -v neodemo_models:/root/.ollama ollama/ollama:latest >/dev/null
sleep 5
docker exec neodemo-ollama ollama pull "$MODEL" >/dev/null

# 3. Install the node in a fresh n8n data directory, as a community package.
#    --legacy-peer-deps: without it npm also installs the `n8n-workflow` peer,
#    which fails to build (gyp) in the official 2.50.5 image -- measured.
mkdir -p "$WORK/n8ndata" "$WORK/out" && chmod 777 "$WORK/n8ndata" "$WORK/out"
cp "$HERE/workflow.json" "$HERE/creds.json" "$HERE/run.sh" "$WORK/"
docker run --rm -v "$WORK":/demo -v "$WORK/n8ndata":/home/node/.n8n --entrypoint sh "$N8N_IMAGE" -c \
  'mkdir -p /home/node/.n8n/nodes && cd /home/node/.n8n/nodes && npm init -y >/dev/null \
   && npm install --no-audit --no-fund --legacy-peer-deps --ignore-scripts /demo/n8n-nodes-neomundi-*.tgz >/dev/null'

# 4. Import and execute the workflow with n8n's own CLI.
docker run --rm --network neodemo -e N8N_DIAGNOSTICS_ENABLED=false \
  -v "$WORK":/demo -v "$WORK/n8ndata":/home/node/.n8n --entrypoint sh "$N8N_IMAGE" /demo/run.sh \
  > "$WORK/n8n_cli.log" 2>&1

# 5. Classify the sub-node records with the connector's own code, then verify.
mkdir -p "$WORK/dossier"
cp "$WORK/out/execution_raw.json" "$WORK/dossier/"
node "$HERE/classify_subnode.mjs" "$WORK/dossier/execution_raw.json" \
  "$WORK/n8ndata/nodes/node_modules/n8n-nodes-neomundi" > "$WORK/dossier/subnode_classification.json"
( cd "$WORK/dossier" && sha256sum execution_raw.json subnode_classification.json > MANIFEST.sha256 )
python3 -I "$HERE/verify_dossier.py" "$WORK/dossier"

docker rm -f neodemo-ollama >/dev/null; docker network rm neodemo >/dev/null
