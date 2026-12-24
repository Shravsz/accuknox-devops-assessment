#!/usr/bin/env bash
# Build the image. Extra arguments go to `docker build`.
# Usage: scripts/build.sh [image] [docker build options...]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

IMAGE="${1:-wisecow:local}"
docker build --pull --tag "$IMAGE" "${@:2}" .
echo "Built $IMAGE"
