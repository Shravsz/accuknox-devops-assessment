#!/usr/bin/env bash
# Scan a local image with Trivy.
# Reports HIGH and CRITICAL; fails only on CRITICAL that already have a fix.
# Usage: scripts/scan.sh [image]
set -euo pipefail

IMAGE="${1:-wisecow:local}"
TRIVY='ghcr.io/aquasecurity/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36'

trivy() {
  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock:ro \
    -v wisecow-trivy-cache:/root/.cache/trivy \
    "$TRIVY" image --quiet --scanners vuln "$@" "$IMAGE"
}

echo '== Report: HIGH and CRITICAL (never fails the build)'
trivy --severity HIGH,CRITICAL --table-mode detailed --exit-code 0

echo '== Gate: CRITICAL with a fix available (fails the build)'
trivy --severity CRITICAL --ignore-unfixed --exit-code 1
echo 'PASS no fixable CRITICAL vulnerabilities'
