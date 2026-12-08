#!/usr/bin/env bash
set -euo pipefail

# Runs only on an isolated GitHub-hosted Kind cluster. No persistent CD agent.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BASE_SHA='6bdb8828ae9e048584042bfdda7f73e2f9bd9552'
IMAGE='ghcr.io/shravsz/accuknox-devops-assessment'
BASE_IMAGE="$IMAGE:sha-$BASE_SHA"
TARGET_IMAGE="$IMAGE:sha-${TARGET_SHA:?TARGET_SHA is required}"
[[ "$TARGET_SHA" =~ ^[0-9a-f]{40}$ ]] || { echo 'Invalid target SHA' >&2; exit 1; }
[[ "$TARGET_SHA" != "$BASE_SHA" ]] || { echo 'Target must differ from baseline' >&2; exit 1; }
[[ "${WISECOW_CLUSTER_DRIVER:-}" == kind ]] || { echo 'Kind driver required' >&2; exit 1; }

TLS_DIR="$(mktemp -d)"
PORT_FORWARD_PID=''
cleanup() {
  if [[ -n "$PORT_FORWARD_PID" ]]; then
    kill "$PORT_FORWARD_PID" 2>/dev/null || true
    wait "$PORT_FORWARD_PID" 2>/dev/null || true
  fi
  rm -f "$TLS_DIR/wisecow.key" "$TLS_DIR/wisecow.crt" "$TLS_DIR/port-forward.log"
  rmdir "$TLS_DIR"
}
trap cleanup EXIT
chmod 700 "$TLS_DIR"
umask 077

check_response() {
  local response="$1"
  [[ "$response" == *'<pre>'* && "$response" == *'(__)'* ]]
}

wait_https_response() {
  local response
  for attempt in {1..30}; do
    if response="$(curl --noproxy '*' --fail --silent --max-time 5 \
      --cacert "$TLS_DIR/wisecow.crt" --resolve wisecow.local:18443:127.0.0.1 \
      https://wisecow.local:18443/)" && check_response "$response"; then
      return 0
    fi
    sleep 2
  done
  echo 'HTTPS did not return Wisecow content within 60 seconds.' >&2
  return 1
}

check_service() {
  kubectl -n wisecow rollout status deployment/wisecow --timeout=180s
  kubectl -n wisecow wait --for=condition=Ready pod -l app.kubernetes.io/name=wisecow --timeout=180s
  kubectl -n wisecow get deployment,pods,service -o wide
  local pod_ip endpoint_ip
  pod_ip="$(kubectl -n wisecow get pods -l app.kubernetes.io/name=wisecow \
    -o jsonpath='{.items[0].status.podIP}')"
  for attempt in {1..30}; do
    endpoint_ip="$(kubectl -n wisecow get endpointslice \
      -l kubernetes.io/service-name=wisecow \
      -o jsonpath='{.items[0].endpoints[0].addresses[0]}')"
    [[ -n "$pod_ip" && "$endpoint_ip" == "$pod_ip" ]] && break
    sleep 1
  done
  kubectl -n wisecow get endpointslice -l kubernetes.io/service-name=wisecow -o wide
  test "$endpoint_ip" = "$pod_ip"
  test "$(kubectl -n wisecow get service wisecow -o jsonpath='{.spec.ports[0].port}')" = 4499
  test "$(kubectl -n wisecow exec deployment/wisecow -- id -u)" = 10001
}

echo 'Checking temporary Kind node'
kubectl get nodes -o wide
kubectl wait --for=condition=Ready nodes --all --timeout=120s

echo "Deploying published baseline image $BASE_IMAGE"
docker pull "$BASE_IMAGE"
kind load docker-image "$BASE_IMAGE" --name wisecow-ci
kubectl apply -f "$ROOT/kubernetes/namespace.yaml"
kubectl apply -f "$ROOT/kubernetes/deployment.yaml" -f "$ROOT/kubernetes/service.yaml"
kubectl -n wisecow set image deployment/wisecow "wisecow=$BASE_IMAGE"
check_service
BASE_POD_UID="$(kubectl -n wisecow get pods -l app.kubernetes.io/name=wisecow -o jsonpath='{.items[0].metadata.uid}')"

kubectl -n wisecow port-forward service/wisecow 4499:4499 --address 127.0.0.1 >"$TLS_DIR/port-forward.log" 2>&1 &
PORT_FORWARD_PID=$!
for attempt in {1..30}; do
  if curl --noproxy '*' --fail --silent --max-time 2 http://127.0.0.1:4499/healthz | grep -qx ok; then break; fi
  sleep 1
done
test "$(curl --noproxy '*' --fail --silent --show-error http://127.0.0.1:4499/healthz)" = ok
for attempt in 1 2 3; do
  check_response "$(curl --noproxy '*' --fail --silent --show-error http://127.0.0.1:4499/)"
  echo "Service HTTP request $attempt passed"
done

echo 'Installing pinned Ingress NGINX Kind manifest'
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.15.1/deploy/static/provider/kind/deploy.yaml
kubectl -n ingress-nginx rollout status deployment/ingress-nginx-controller --timeout=240s

openssl req -x509 -newkey rsa:3072 -sha256 -nodes -days 1 \
  -keyout "$TLS_DIR/wisecow.key" -out "$TLS_DIR/wisecow.crt" \
  -subj '/CN=wisecow.local' -addext 'subjectAltName=DNS:wisecow.local' >/dev/null 2>&1
openssl verify -CAfile "$TLS_DIR/wisecow.crt" "$TLS_DIR/wisecow.crt"
openssl x509 -in "$TLS_DIR/wisecow.crt" -noout -checkhost wisecow.local
kubectl -n wisecow create secret tls wisecow-tls \
  --cert="$TLS_DIR/wisecow.crt" --key="$TLS_DIR/wisecow.key"
for attempt in {1..15}; do
  if kubectl apply -f "$ROOT/kubernetes/ingress.yaml"; then break; fi
  sleep 2
done
kubectl -n wisecow get ingress wisecow >/dev/null
test "$(kubectl -n wisecow get secret wisecow-tls -o jsonpath='{.type}')" = kubernetes.io/tls
kubectl -n wisecow get ingress wisecow -o wide

for attempt in {1..30}; do
  if curl --noproxy '*' --fail --silent --max-time 3 \
    --cacert "$TLS_DIR/wisecow.crt" --resolve wisecow.local:18443:127.0.0.1 \
    https://wisecow.local:18443/healthz | grep -qx ok; then break; fi
  sleep 2
done
test "$(curl --noproxy '*' --fail --silent --show-error \
  --cacert "$TLS_DIR/wisecow.crt" --resolve wisecow.local:18443:127.0.0.1 \
  https://wisecow.local:18443/healthz)" = ok
wait_https_response
echo 'Trusted HTTPS Ingress response passed'

echo "Polling successful CI and deploying new image $TARGET_IMAGE"
"$ROOT/scripts/cd-poll.sh"
test "$(kubectl -n wisecow get deployment wisecow -o jsonpath='{.spec.template.spec.containers[0].image}')" = "$TARGET_IMAGE"
NEW_POD_UID="$(kubectl -n wisecow get pods -l app.kubernetes.io/name=wisecow -o jsonpath='{.items[0].metadata.uid}')"
[[ -n "$NEW_POD_UID" && "$NEW_POD_UID" != "$BASE_POD_UID" ]]
test "$(<"$XDG_STATE_HOME/wisecow-cd/deployed-sha")" = "$TARGET_SHA"
check_service
wait_https_response
echo 'Post-rollout trusted HTTPS response passed'

if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  printf '### Temporary Kind integration passed\n\nBaseline: %s\n\nUpdated: %s\n\n' "$BASE_IMAGE" "$TARGET_IMAGE" >> "$GITHUB_STEP_SUMMARY"
  printf 'Verified node, pod readiness, Service endpoint, non-root UID, three HTTP requests, trusted HTTPS, and a new-pod rollout via the CD poller. The cluster is temporary.\n' >> "$GITHUB_STEP_SUMMARY"
fi
