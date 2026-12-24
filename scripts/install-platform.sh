#!/usr/bin/env bash
# Install what Wisecow needs from the cluster: Traefik (ingress controller)
# and cert-manager (issues the TLS certificate). Safe to run again.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

TRAEFIK_CHART='43.3.1'        # Traefik v3.8.2
CERT_MANAGER_CHART='v1.22.0'

helm upgrade --install traefik oci://ghcr.io/traefik/helm/traefik \
  --version "$TRAEFIK_CHART" --namespace traefik --create-namespace \
  --values cluster/traefik-values.yaml --wait --timeout 5m &
traefik_pid=$!

helm upgrade --install cert-manager oci://quay.io/jetstack/charts/cert-manager \
  --version "$CERT_MANAGER_CHART" --namespace cert-manager --create-namespace \
  --set crds.enabled=true --wait --timeout 5m &
cert_manager_pid=$!

# Wait for each by PID, so a failure in either one stops the script.
wait "$traefik_pid"
wait "$cert_manager_pid"

kubectl get pods --namespace traefik
kubectl get pods --namespace cert-manager
