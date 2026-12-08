#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TLS_DIR="$ROOT/tls"
mkdir -p "$TLS_DIR"
chmod 700 "$TLS_DIR"
umask 077
if [[ -e "$TLS_DIR/wisecow.key" && -e "$TLS_DIR/wisecow.crt" ]]; then
  echo 'Reusing existing local TLS certificate.'
elif [[ -e "$TLS_DIR/wisecow.key" || -e "$TLS_DIR/wisecow.crt" ]]; then
  echo 'Incomplete TLS pair found; refusing to overwrite it.' >&2
  exit 1
else
  openssl req -x509 -newkey rsa:3072 -sha256 -nodes -days 30 \
    -keyout "$TLS_DIR/wisecow.key" -out "$TLS_DIR/wisecow.crt" \
    -subj '/CN=wisecow.local' -addext 'subjectAltName=DNS:wisecow.local'
fi
openssl verify -CAfile "$TLS_DIR/wisecow.crt" "$TLS_DIR/wisecow.crt"
openssl x509 -in "$TLS_DIR/wisecow.crt" -checkend 86400 -noout
openssl x509 -in "$TLS_DIR/wisecow.crt" -noout -ext subjectAltName | grep -q 'DNS:wisecow.local'
cmp -s \
  <(openssl x509 -in "$TLS_DIR/wisecow.crt" -pubkey -noout | openssl sha256) \
  <(openssl pkey -in "$TLS_DIR/wisecow.key" -pubout | openssl sha256)
if [[ "${1:-}" == '--generate-only' ]]; then
  printf 'Certificate generated locally; Kubernetes Secret not created.\n'
  exit 0
fi
kubectl -n wisecow create secret tls wisecow-tls \
  --cert="$TLS_DIR/wisecow.crt" --key="$TLS_DIR/wisecow.key" \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f "$ROOT/kubernetes/ingress.yaml"
printf 'Certificate and private key remain local in %s (ignored by Git).\n' "$TLS_DIR"
