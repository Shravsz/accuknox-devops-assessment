#!/usr/bin/env bash
# Lint everything with pinned tools. CI runs this same script.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

HADOLINT='hadolint/hadolint:v2.17.0-alpine@sha256:4bddb3dfc0f5183dfd32ddd0d63b4371a472b1845dd967aef63bc2cd7a89a480'
SHELLCHECK='koalaman/shellcheck:v0.12.0@sha256:58f379f5dc85dd049c9795f66706745f7cf9c8638f5149f4a5b87c0d42de4149'
KUBECONFORM='ghcr.io/yannh/kubeconform:v0.8.0@sha256:faffaf43f95aa6425306e1ab8d6fcad72acb9049158f38e574c085ea1ec0f64e'
ACTIONLINT='rhysd/actionlint:1.7.12@sha256:b1934ee5f1c509618f2508e6eb47ee0d3520686341fec936f3b79331f9315667'
KUBERNETES_VERSION='1.36.4'
# Schemas for the cert-manager and Traefik resources, pinned by commit.
CRD_SCHEMAS='https://raw.githubusercontent.com/datreeio/CRDs-catalog/949aa8790a8382b195262b7b0655f7c91989fb62/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json'

echo '== hadolint'
docker run --rm -i "$HADOLINT" hadolint - < Dockerfile

# wisecow-source/ is upstream code we keep unmodified, so it is not linted.
echo '== shellcheck'
docker run --rm -v "$PWD:/repo:ro" -w /repo "$SHELLCHECK" scripts/*.sh

echo '== actionlint'
docker run --rm -v "$PWD:/repo:ro" -w /repo "$ACTIONLINT" -color

echo '== kubeconform'
# kubeconform downloads schemas and sometimes stalls. Retry only when it times
# out (exit code 124); a validation error still fails at once.
for attempt in 1 2 3; do
  code=0
  timeout 30 docker run --rm --init -v "$PWD/k8s:/k8s:ro" "$KUBECONFORM" \
    -strict -summary -verbose -kubernetes-version "$KUBERNETES_VERSION" \
    -schema-location default -schema-location "$CRD_SCHEMAS" /k8s || code=$?
  [[ "$code" == 124 ]] || break
  echo "kubeconform timed out (attempt $attempt of 3)" >&2
done
[[ "$code" == 0 ]] || exit "$code"

echo 'PASS all linters'
