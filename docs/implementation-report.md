# Implementation report

## Scope and provenance

Only AccuKnox Problem Statement 1 is implemented. Original Wisecow source, README, and license match upstream commit `32b220c9deecb46d621f6c849599d838b39ad488`. The upstream Bash script is unchanged.

## Implemented locally

- Non-root Debian-based image with `bash`, `fortune-mod`, `fortunes-min`, `cowsay`, `netcat-openbsd`, and `socat` on port 4499. The original script is preserved unchanged; a production HTTP adapter handles repeated connections and exposes `/healthz`.
- Kubernetes namespace, one-replica Deployment, ClusterIP Service, and TLS Ingress.
- Resource requests/limits, non-root security context, no privilege escalation, read-only root filesystem, dropped capabilities, bounded writable `/tmp`, and HTTP liveness/readiness probes.
- GitHub Actions workflow that builds and smoke-tests before pushing an immutable commit-tagged image to GHCR on main pushes.
- Local pull-based CD poller and user timer templates; it deploys only the newest successful CI run.
- Self-signed local TLS generation, Kubernetes Secret creation, and HTTPS verification with explicit certificate trust.
- Build, smoke-test, deployment, CD, and TLS scripts.

## Verified in this workspace

- Assessment PDF read successfully; only Problem Statement 1 used.
- Original upstream source and LICENSE copied byte-for-byte and Bash syntax validated in Phase 2.
- Git initialized on `main`; assessment PDF ignored.
- Each Bash script, including the adapter and upstream script, passed `bash -n` syntax validation.
- Host Docker Engine 29.8.1 was accessible with authorized host execution. The image built successfully and the temporary container passed three consecutive HTTP requests, cow-output checks, `/healthz`, UID 10001, and running-state checks. `docker logs` showed the `socat` listener and request handling. Initial tests exposed a missing fortunes database and unreliable upstream FIFO/netcat serving; both were corrected without altering upstream files.
- Host `kubectl` v1.35.11 parsed all four Kubernetes manifests with `create --dry-run=client --validate=false`. This does **not** replace server-side API validation.
- The GitHub Actions workflow passed `rhysd/actionlint:1.7.12` with no findings.
- Host GitHub CLI is authenticated as `Shravsz`; no remote repository was created or changed.
- Official Minikube v1.39.0 Linux AMD64 binary and checksum were downloaded. Binary SHA256 matched the official checksum `b738496da01be06bbaf80c688f57ce25acd3849fbb518155f3a88e03ef555aa4`. Installation is pending a manual sudo command.
- Local self-signed certificate generation and `openssl verify` succeeded. The certificate has DNS SAN `wisecow.local`, and the private key is mode `0600` inside ignored `tls/`. No Kubernetes Secret was created yet.
- Current host resources: 8 logical CPUs, 7.5 GiB total RAM, 1.3 GiB available RAM, 368 GiB free disk. Minikube was intentionally not started.

## Not yet verified

- Kubernetes server-side API validation against a running cluster.
- Minikube installation/startup and live Kubernetes rollout.
- Ingress/TLS HTTPS behavior.
- GitHub Actions and GHCR publication (no approved remote repository exists yet).
- Automated CD timer activation and end-to-end rollout.
- A live CI run is pending; the workflow cannot run until an approved remote exists.
- Local Git commit is pending exact staging-set and sensitive-file review.

## Current blockers

Available RAM is 1.3 GiB, below the 4 GiB safety threshold before Minikube startup. Minikube binary installation needs user-authorized sudo. Remote repository creation and publishing require explicit user approval; live CI, GHCR, Kubernetes, TLS Ingress, and CD cannot be demonstrated before those prerequisites.

## Evidence to add before submission

Record actual outputs of `./scripts/build.sh`, `./scripts/smoke-test.sh`, `kubectl -n wisecow rollout status deployment/wisecow`, `./scripts/verify-https.sh`, a successful GitHub Actions run, a GHCR tag, and a subsequent CD timer rollout. Do not mark these as passed until they execute successfully.
