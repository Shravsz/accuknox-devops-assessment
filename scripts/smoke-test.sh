#!/usr/bin/env bash
set -euo pipefail

IMAGE="${1:-wisecow:local}"
NAME="wisecow-smoke-$$"
cleanup() { docker rm -f "$NAME" >/dev/null 2>&1 || true; }
trap cleanup EXIT

docker run --detach --rm --name "$NAME" --publish 127.0.0.1::4499 "$IMAGE" >/dev/null
PORT="$(docker port "$NAME" 4499/tcp | sed -n 's/.*://p' | head -n 1)"
test -n "$PORT"

for request in 1 2 3; do
  response="$(curl --fail --silent --show-error --max-time 5 --retry 3 --retry-delay 1 --retry-connrefused "http://127.0.0.1:${PORT}/")"
  printf '%s' "$response" | grep -q '<pre>'
  printf '%s' "$response" | grep -Fq '(__)'
  printf 'HTTP request %s passed\n' "$request"
done

test "$(curl --fail --silent --show-error --max-time 5 "http://127.0.0.1:${PORT}/healthz")" = ok
test "$(docker exec "$NAME" id -u)" = 10001
test "$(docker inspect --format '{{.State.Running}}' "$NAME")" = true
docker logs "$NAME"
