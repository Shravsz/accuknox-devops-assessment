#!/usr/bin/env bash
# Send bursts of simultaneous HTTPS requests and count how many return a cow.
# Usage: scripts/load-test.sh [requests-per-burst] [bursts]
set -euo pipefail

PARALLEL="${1:-20}"
BURSTS="${2:-10}"
OUT="$(mktemp -d)"
trap 'rm -rf "$OUT"' EXIT
kubectl -n wisecow get secret wisecow-tls -o jsonpath='{.data.ca\.crt}' | base64 -d > "$OUT/ca"

total=0
for burst in $(seq "$BURSTS"); do
  for i in $(seq "$PARALLEL"); do
    curl --noproxy '*' --silent --max-time 30 --cacert "$OUT/ca" \
      --resolve wisecow.local:443:127.0.0.1 --output "$OUT/body.$i" \
      --write-out '%{http_code} %{time_total}\n' https://wisecow.local/ > "$OUT/meta.$burst.$i" &
  done
  wait
  ok="$(cat "$OUT"/body.* | grep -Fc '(__)' || true)"
  total=$((total + ok))
  echo "burst $burst: $ok/$PARALLEL returned a cow"
  rm -f "$OUT"/body.*
  sleep 1
done

echo "TOTAL: $total/$((PARALLEL * BURSTS))"
echo 'HTTP status codes:'
cat "$OUT"/meta.* | cut -d' ' -f1 | sort | uniq -c
echo "slowest request: $(cat "$OUT"/meta.* | cut -d' ' -f2 | sort -n | tail -n 1)s"
