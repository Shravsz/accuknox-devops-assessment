#!/usr/bin/env bash
set -euo pipefail

# Poll-based CD: runs on the machine hosting Minikube. No inbound connection
# or persistent GitHub Actions runner is required.
REPO='Shravsz/accuknox-devops-assessment'
IMAGE='ghcr.io/shravsz/accuknox-devops-assessment'
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/wisecow-cd"
STATE_FILE="$STATE_DIR/deployed-sha"

DRIVER="${WISECOW_CLUSTER_DRIVER:-minikube}"
case "$DRIVER" in
  minikube) test "$(minikube status --format '{{.Host}}')" = Running ;;
  kind) kind get clusters | grep -Fxq wisecow-ci ;;
  *) echo "Unsupported cluster driver: $DRIVER" >&2; exit 1 ;;
esac
RUN="$(gh run list --repo "$REPO" --workflow ci.yml --branch main --event push \
  --status success --limit 1 --json headSha --jq '.[0].headSha // empty')"
[[ "$RUN" =~ ^[0-9a-f]{40}$ ]] || { echo 'No successful CI image found.' >&2; exit 1; }
if [[ -n "${WISECOW_EXPECTED_SHA:-}" && "$RUN" != "$WISECOW_EXPECTED_SHA" ]]; then
  echo "Latest successful CI SHA differs from expected SHA; refusing rollout." >&2
  exit 1
fi
if [[ -f "$STATE_FILE" ]] && [[ "$(<"$STATE_FILE")" == "$RUN" ]]; then
  printf 'Already deployed %s\n' "$RUN"
  exit 0
fi

TAG="$IMAGE:sha-$RUN"
DOCKER_CONFIG_DIR="$(mktemp -d)"
cleanup() { rm -f "$DOCKER_CONFIG_DIR/config.json"; rmdir "$DOCKER_CONFIG_DIR"; }
trap cleanup EXIT
export DOCKER_CONFIG="$DOCKER_CONFIG_DIR"
if ! docker pull "$TAG"; then
  # Private GHCR packages need read:packages; keep credentials out of the
  # user's normal Docker config and avoid login for public images.
  gh auth token | docker login ghcr.io --username Shravsz --password-stdin >/dev/null
  docker pull "$TAG"
fi
case "$DRIVER" in
  minikube) minikube image load "$TAG" ;;
  kind) kind load docker-image "$TAG" --name wisecow-ci ;;
esac
kubectl -n wisecow set image deployment/wisecow "wisecow=$TAG"
kubectl -n wisecow rollout status deployment/wisecow --timeout=180s
mkdir -p "$STATE_DIR"
printf '%s\n' "$RUN" > "$STATE_FILE"
printf 'Deployed %s\n' "$TAG"
