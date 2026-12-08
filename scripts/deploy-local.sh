#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="${1:-wisecow:local}"

kubectl apply -f "$ROOT/kubernetes/namespace.yaml"
minikube image load "$IMAGE"
kubectl apply -f "$ROOT/kubernetes/deployment.yaml" -f "$ROOT/kubernetes/service.yaml"
kubectl -n wisecow set image deployment/wisecow "wisecow=$IMAGE"
kubectl -n wisecow rollout status deployment/wisecow --timeout=180s
kubectl -n wisecow get pods,service
