#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="${1:-wisecow:local}"
docker build --pull --tag "$IMAGE" "$ROOT"
printf 'Built %s\n' "$IMAGE"
