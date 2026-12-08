#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IP="$(minikube ip)"
curl --fail --silent --show-error --max-time 15 \
  --cacert "$ROOT/tls/wisecow.crt" \
  --resolve "wisecow.local:443:$IP" \
  https://wisecow.local/ | grep -q '<pre>'
printf 'Trusted-local-certificate HTTPS smoke test passed at %s\n' "$IP"
