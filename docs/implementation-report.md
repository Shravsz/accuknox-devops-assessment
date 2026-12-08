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
- A separate read-only GitHub-hosted Kind integration workflow using the existing Kubernetes manifests and shared CD poller. It deploys a published baseline, tests Service and TLS Ingress, then rolls out the newest successful CI image. The cluster and temporary TLS files are deleted after the run; this is not persistent CD.

## Verified in this workspace

- Assessment PDF read successfully; only Problem Statement 1 used.
- Original upstream source and LICENSE copied byte-for-byte and Bash syntax validated in Phase 2.
- Git initialized on `main`; assessment PDF ignored.
- Each Bash script, including the adapter and upstream script, passed `bash -n` syntax validation.
- Host Docker Engine 29.8.1 was accessible with authorized host execution. The image built successfully and the temporary container passed three consecutive HTTP requests, cow-output checks, `/healthz`, UID 10001, and running-state checks. `docker logs` showed the `socat` listener and request handling. Initial tests exposed a missing fortunes database and unreliable upstream FIFO/netcat serving; both were corrected without altering upstream files.
- Host `kubectl` v1.35.11 parsed all four Kubernetes manifests with `create --dry-run=client --validate=false`. This does **not** replace server-side API validation.
- The GitHub Actions workflow passed `rhysd/actionlint:1.7.12` with no findings.
- Host GitHub CLI is authenticated as `Shravsz`. No new repository was created and repository visibility was not changed.
- The user-created repository was verified empty, configured as `origin`, and initial commit `fd009f85c37e8d1d07274a7f10a3f06e04ea3682` pushed to `main`. GitHub's file listing and remote ref confirmed the push. GitHub reported the repository as public; its visibility was not changed.
- [GitHub Actions run 48106000636](https://github.com/Shravsz/accuknox-devops-assessment/actions/runs/48106000636) completed successfully: both `build-and-test` and `publish` jobs passed for that commit.
- The published `sha-fd009f85c37e8d1d07274a7f10a3f06e04ea3682` GHCR image was anonymously readable, pulled, and passed the same repeated-HTTP, health, UID and logs smoke test. Pull digest: `sha256:70c5e22b3b5a8df283e33f0c85df2a80b0f2d8e949c78c036872070fa6e2783b`.
- [Kind run 48111788040](https://github.com/Shravsz/accuknox-devops-assessment/actions/runs/48111788040) passed: v1.35.0 node Ready; published baseline image `sha-6bdb882...` deployed with 1/1 Ready Pod; Service port 4499 and EndpointSlice address matched the Pod; three Service HTTP requests returned Wisecow content; container UID was 10001; ephemeral certificate verified and `wisecow.local` matched; HTTPS through Ingress returned Wisecow content with explicit trust. The shared CD poller found the successful CI image `sha-5d8060c...`, loaded it into Kind, completed rollout, produced a new Pod UID, and passed post-rollout trusted HTTPS. The cluster deletion step passed. Logs and job summary are the evidence; no certificate or key was uploaded.
- Official Minikube v1.39.0 Linux AMD64 binary and checksum were downloaded. Binary SHA256 matched the official checksum `b738496da01be06bbaf80c688f57ce25acd3849fbb518155f3a88e03ef555aa4`. It was installed in `~/.local/bin` without sudo; a fresh login shell reported v1.39.0.
- Local self-signed certificate generation and `openssl verify` succeeded. The certificate has DNS SAN `wisecow.local`, and the private key is mode `0600` inside ignored `tls/`. No Kubernetes Secret was created yet.
- Current host resources: 8 logical CPUs, 7.5 GiB total RAM, 1.3 GiB available RAM, 368 GiB free disk. Minikube was intentionally not started.

## Not yet verified

- Local Minikube startup and rollout. Kind provided live Kubernetes API validation, but does not verify the laptop's cluster path.
- [Initial Kind run 48110811004](https://github.com/Shravsz/accuknox-devops-assessment/actions/runs/48110811004) failed when an immediate post-rollout HTTPS request returned HTTP 503. A bounded retry and EndpointSlice check fixed that race; the complete rerun passed.
- Local Minikube Ingress/TLS behavior. Trusted HTTPS was verified on temporary Kind only.
- GHCR package-version API inspection returned HTTP 403 because the local token lacks `read:packages`. This does not block anonymous pull of the published image.
- Persistent local CD timer activation and end-to-end Minikube rollout. The shared poller was tested end-to-end on temporary Kind, but no persistent deployment or timer was activated.
- The initial commit passed exact staging-set and high-confidence secret review. The PDF, TLS key, kubeconfig and local credential directories were excluded.

## Current blockers

Available RAM was 1.3 GiB on the latest local check, below the 4 GiB safety threshold before Minikube startup. GHCR pulls work anonymously at present; if package visibility changes, use secure `gh auth refresh -s read:packages` without sharing the token. Temporary Kind demonstrated Kubernetes, TLS Ingress, and the CD rollout logic, but not an always-running deployment or persistent local timer. The user-created repository is already public; no visibility change was made.

The hosted Kind workflow is an alternative for integration evidence while local Minikube is memory-blocked. Its Ingress NGINX controller is pinned to v1.15.1 and used only in the temporary test cluster; upstream has archived that controller repository, so it is not presented as a production ingress strategy. Both the failed and passing runs executed their temporary-cluster cleanup steps.

## Evidence to add before submission

Record actual outputs of `./scripts/build.sh`, `./scripts/smoke-test.sh`, `kubectl -n wisecow rollout status deployment/wisecow`, `./scripts/verify-https.sh`, a successful GitHub Actions run, a GHCR tag, and a subsequent CD timer rollout. Do not mark these as passed until they execute successfully.
