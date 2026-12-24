#!/usr/bin/env bash
# Test the deployed app from outside the cluster, through the ingress.
# Certificates are always verified; curl's -k flag is never used.
set -euo pipefail

HOST='wisecow.local'
ADDRESS="${INGRESS_ADDRESS:-127.0.0.1}"
CA="$(mktemp)"
trap 'rm -f "$CA"' EXIT

# ca.crt is the public CA certificate. The private key is not read.
kubectl -n wisecow get secret wisecow-tls -o jsonpath='{.data.ca\.crt}' | base64 -d > "$CA"

request() {
  curl --noproxy '*' --silent --show-error --max-time 10 \
    --resolve "$HOST:443:$ADDRESS" --resolve "$HOST:80:$ADDRESS" "$@"
}

# The ingress may need a few seconds to pick up a new certificate or pod.
body=''
for _ in {1..20}; do
  if body="$(request --fail --cacert "$CA" "https://$HOST/" 2>/dev/null)"; then break; fi
  sleep 2
done

[[ "$body" == *'<pre>'* && "$body" == *'(__)'* && "$body" == *'||----w |'* ]] ||
  { echo "FAIL no cowsay output over HTTPS. Got: $body" >&2; exit 1; }
printf '%s\n' "$body"
echo 'PASS HTTPS is trusted with the generated CA and returns cowsay output'

# Without our CA the same request must fail (60 = certificate not trusted).
code=0
request --output /dev/null "https://$HOST/" 2>/dev/null || code=$?
[[ "$code" == 60 ]] || { echo "FAIL expected curl error 60 without the CA, got $code" >&2; exit 1; }
echo 'PASS the certificate is rejected without the CA, so verification is real'

redirect="$(request --output /dev/null --write-out '%{http_code} %{redirect_url}' "http://$HOST/")"
[[ "$redirect" =~ ^30[18]\ https://$HOST/$ ]] ||
  { echo "FAIL expected a permanent redirect to HTTPS, got: $redirect" >&2; exit 1; }
echo "PASS HTTP redirects to HTTPS: $redirect"
