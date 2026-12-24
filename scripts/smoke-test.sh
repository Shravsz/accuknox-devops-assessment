#!/usr/bin/env bash
# Test one image under the same restrictions Kubernetes applies to it.
# Usage: scripts/smoke-test.sh [image]
set -euo pipefail

IMAGE="${1:-wisecow:local}"
NAME="wisecow-smoke-$$"
trap 'docker rm -f "$NAME" >/dev/null 2>&1 || true' EXIT

docker run --detach --name "$NAME" --publish 127.0.0.1::4499 \
  --read-only --tmpfs /work:uid=10001,gid=10001,mode=0700 \
  --cap-drop ALL --security-opt no-new-privileges "$IMAGE" >/dev/null
URL="http://$(docker port "$NAME" 4499/tcp | head -n 1)/"

for request in 1 2 3; do
  body="$(curl -fsS --max-time 5 --retry 5 --retry-delay 1 --retry-all-errors "$URL")"
  grep -Fq '(__)' <<<"$body" || { echo "No cow in response $request" >&2; exit 1; }
  echo "PASS request $request returned a cow"
done
printf '%s\n' "$body"

test "$(docker exec "$NAME" id -u)" = 10001
echo 'PASS runs as UID 10001 (non-root)'
pid1="$(docker exec "$NAME" cat /proc/1/cmdline | tr '\0' ' ')"
[[ "$pid1" == *'tini -- /usr/local/bin/wisecow.sh'* ]]
echo 'PASS tini is PID 1 and runs the original wisecow.sh'

docker stop --timeout 10 "$NAME" >/dev/null
code="$(docker inspect --format '{{.State.ExitCode}}' "$NAME")"
[[ "$code" == 143 ]] || { echo "Expected exit 143 (SIGTERM), got $code" >&2; exit 1; }
echo 'PASS stops on SIGTERM instead of being killed'
