#!/usr/bin/env bash
# Deploy one exact image to the current kubectl context and wait until ready.
# Usage: scripts/deploy.sh <image>
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

IMAGE="${1:?Usage: scripts/deploy.sh <image>}"

for file in k8s/*.yaml; do
  if [[ "$file" == k8s/deployment.yaml ]]; then
    # --local edits the YAML, not the cluster, so the default tag never runs.
    kubectl set image --local -f "$file" "wisecow=$IMAGE" -o yaml | kubectl apply -f -
  else
    kubectl apply -f "$file"
  fi
done

kubectl -n wisecow wait --for=condition=Ready certificate/wisecow-tls --timeout=120s
kubectl -n wisecow rollout status deployment/wisecow --timeout=180s
kubectl -n wisecow get deployment,pods,service,ingress,certificate -o wide
