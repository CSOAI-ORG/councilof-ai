#!/usr/bin/env bash
# Stops the lab. Keeps lab-data (results, cards, TEST key) in place.
set -euo pipefail
cd "$(dirname "$0")"
podman-compose -f compose.yaml down
