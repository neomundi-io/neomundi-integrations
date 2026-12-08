#!/bin/sh
# Runs INSIDE the n8n container. No NeoMundi key, Submit off: no socket to NeoMundi.
set -e
n8n import:credentials --input=/demo/creds.json
n8n import:workflow --input=/demo/workflow.json
n8n execute --id=neoDemoProv00001 --rawOutput > /demo/out/execution_raw.json
