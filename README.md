# Wisecow on Kubernetes

AccuKnox DevOps Trainee Practical Assessment - Problem Statement 1 only.

The application uses the fortune-and-cowsay behavior of the original [nyrahul/wisecow](https://github.com/nyrahul/wisecow) Bash server at commit `32b220c9deecb46d621f6c849599d838b39ad488`. Its source and Apache-2.0 license are preserved unchanged in `wisecow-source/`. A small production HTTP adapter in `app/wisecow-handler.sh` serves the responses reliably under `socat`; the original script remains available for attribution and inspection. The assessment PDF is deliberately not committed or sent to Docker.

## Architecture

```mermaid
flowchart LR
  A[Push to main] --> B[GitHub Actions: build + 3 HTTP smoke requests]
  B --> C[GHCR image tagged sha-COMMIT]
  C --> D[Temporary Kind workflow on hosted runner]
  D --> E[Baseline image, CD poller, new image rollout]
  E --> F[Kind Service + HTTPS Ingress tests]
  C -. local machine available .-> G[Optional local CD poller + user timer]
  G --> H[Minikube rollout]
  I[Local browser / curl] --> J[Minikube Ingress: HTTPS wisecow.local]
  J --> K[ClusterIP Service :4499]
  K --> H
```

Two paths are intentionally separate. [The Kind workflow](.github/workflows/kubernetes-integration.yml) creates an isolated cluster on a GitHub-hosted runner after successful main-branch publication, runs live tests, and deletes it. It is **temporary integration testing, not a persistent deployment**. The optional local poller checks successful builds and updates Minikube; it works only while this laptop, Minikube, a user timer, Docker, and GitHub authentication are available. The timer is **not activated**. A GitHub-hosted runner cannot directly reach the private laptop cluster without a tunnel or local agent.

## Prerequisites

- Ubuntu x86-64, Docker daemon usable by your user, Git, `kubectl`, Minikube, `gh`, OpenSSL, and `curl`.
- At least 4 GiB **available** RAM before starting Minikube. At the latest check, only 1.5 GiB was available, so do not start it yet.
- The existing [GitHub repository](https://github.com/Shravsz/accuknox-devops-assessment), which GitHub currently reports as **public**. Its visibility was not changed. `gh auth status` succeeds on the host. Do not put tokens into files or chat.

### Minikube installation

Minikube v1.39.0 was downloaded from the official release, its SHA256 was verified against the matching official checksum, and it was installed without sudo at `~/.local/bin/minikube`. A fresh login shell found it and reported v1.39.0. If your existing terminal does not find it, open a new terminal or run `export PATH="$HOME/.local/bin:$PATH"` there. No cluster was started because RAM is insufficient.

Minikube itself must not be started until enough memory is available.

## Local image and test

```bash
./scripts/build.sh wisecow:local
./scripts/smoke-test.sh wisecow:local
```

The smoke test starts an ephemeral container, performs three HTTP requests, checks the cow output, health endpoint, non-root UID, and container logs, then removes that test container. The original server's FIFO/netcat loop was unreliable for repeated requests in the image; the adapter preserves the content while serving HTTP on port 4499.

## Kubernetes deployment

When `free -h` shows at least 4 GiB available and Docker is working:

```bash
minikube start --driver=docker --cpus=2 --memory=3072mb --disk-size=20g --kubernetes-version=v1.36.0
minikube addons enable ingress
./scripts/deploy-local.sh wisecow:local
kubectl -n wisecow port-forward service/wisecow 4499:4499
```

In another terminal, test `curl --fail http://127.0.0.1:4499/`. The Deployment uses a non-root user, dropped Linux capabilities, a read-only root filesystem, a bounded `/tmp` volume, resource requests/limits, and HTTP probes against the adapter's `/healthz` endpoint.

## Local HTTPS demonstration

```bash
./scripts/create-tls.sh
./scripts/verify-https.sh
```

The TLS script creates a 30-day self-signed certificate for `wisecow.local` with a DNS SAN, installs it as a Kubernetes TLS Secret, then applies the Ingress. The private key and certificate remain in the ignored `tls/` directory. The HTTPS check passes the local certificate explicitly via `--cacert`: this establishes trust for that command without weakening system-wide certificate checks. A browser will not trust the self-signed certificate unless you intentionally add it to that browser's trust store.

## CI and local continuous deployment

The workflow at `.github/workflows/ci.yml` builds and tests on pull requests and main pushes. Successful main builds publish `ghcr.io/shravsz/accuknox-devops-assessment:sha-<40-character-commit>` using the built-in `GITHUB_TOKEN` with `packages: write`. It does not publish on pull requests. [Initial run 48106000636](https://github.com/Shravsz/accuknox-devops-assessment/actions/runs/48106000636) passed both build-and-test and publish jobs for commit `fd009f85c37e8d1d07274a7f10a3f06e04ea3682`. That exact GHCR image was independently pulled anonymously and passed the local smoke test. The package-version API still denies the local `gh` token because it lacks `read:packages`, but this does not block anonymous pulls while this package remains public.

### Hosted Kubernetes integration test

After a successful `main` push build, the separate [Kind workflow](.github/workflows/kubernetes-integration.yml) checks out that exact commit with read-only permissions. It creates a disposable Kubernetes v1.35 cluster, deploys a known published baseline image using the existing manifests, and checks nodes, pod readiness, Service EndpointSlices, non-root execution, and repeated HTTP responses. It installs a pinned Ingress NGINX Kind manifest, generates a one-day self-signed certificate only on the runner, and verifies HTTPS with explicit certificate trust and hostname validation. Finally it runs the shared [CD poller](scripts/cd-poll.sh) in Kind mode against the newly published commit-tagged image and verifies a new Pod and post-rollout HTTPS response. The workflow writes safe evidence to Actions logs and the job summary, then deletes the cluster. Private key and kubeconfig are never uploaded. Ingress NGINX is archived upstream, so this pinned controller is for short-lived assessment tests only, not a production recommendation.

[Kind run 48111788040](https://github.com/Shravsz/accuknox-devops-assessment/actions/runs/48111788040) passed all these checks: a Ready v1.35.0 node, Ready baseline Deployment/Pod, Service EndpointSlice, three HTTP requests, certificate hostname/trust, HTTPS response, CI-image update from `6bdb882` to `5d8060c`, new Pod, and post-rollout HTTPS response. The first run failed on an immediate post-rollout HTTP 503 despite a Ready Pod; the integration script now waits for EndpointSlice and Ingress propagation with a bounded retry. The passing workflow deleted its Kind cluster. This is evidence of ephemeral integration, **not** an always-running deployment.

The Kind test exercises the real image-loading and rollout path of the poller, but its cluster is deleted after each run. It does **not** prove that the optional local systemd timer is running or that Minikube is continuously deployed.

To activate local CD **after** Minikube is running, GHCR access works, and you approve installation of a persistent user timer:

```bash
gh auth refresh -s read:packages
mkdir -p ~/.config/systemd/user
cp systemd/wisecow-cd.service systemd/wisecow-cd.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now wisecow-cd.timer
systemctl --user list-timers wisecow-cd.timer
```

The poller (`scripts/cd-poll.sh`) uses a temporary Docker configuration directory, tries an anonymous pull first, and uses a short-lived `gh` token only if a package requires login. It loads an immutable commit tag into Minikube, waits for rollout success, and records the deployed commit locally. No GitHub-hosted workflow receives kubeconfig. Check `journalctl --user -u wisecow-cd.service -n 50` for results. This timer is provided but has **not** been activated.

## Project documents

- [Assessment checklist](docs/requirements-checklist.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Implementation and test report](docs/implementation-report.md)
- [Final submission and screenshot checklist](docs/submission-checklist.md)

Do not commit the original assessment PDF, credentials, kubeconfig, or TLS private key. Review `git status --short` and `git diff --cached` before each commit. The PDF itself conflicts on whether the final repository is private or public; the existing user-created repository is public, and this project does not change its visibility.
