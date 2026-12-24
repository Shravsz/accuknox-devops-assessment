# Wisecow on Kubernetes

[![CI/CD](https://github.com/Shravsz/accuknox-devops-assessment/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Shravsz/accuknox-devops-assessment/actions/workflows/ci.yml)

AccuKnox DevOps Trainee Practical Assessment, Problem Statements 1 and 2.

- **Problem Statement 1**, Wisecow on Kubernetes, is described on this page.
- **Problem Statement 2**, system and application health checks in Python, is in [scripts/monitoring/](scripts/monitoring/README.md).

[Wisecow](https://github.com/nyrahul/wisecow) is a tiny Bash web server that answers every request with a cow saying a random fortune. This repository packages the original, unmodified script in a container, runs it on Kubernetes behind HTTPS, and builds, scans, publishes and deploys it on pushes to `main`, except those that [change only the monitoring files](#cicd).

## Requirements

| Requirement from the PDF | Where |
|---|---|
| Wisecow source code | [wisecow-source/](wisecow-source/), identical to upstream commit `32b220c` |
| Dockerfile | [Dockerfile](Dockerfile) |
| Kubernetes manifests | [k8s/](k8s/) |
| Exposed as a Kubernetes Service | [k8s/service.yaml](k8s/service.yaml) |
| GitHub Actions: build and push the image | [ci.yml](.github/workflows/ci.yml), jobs `build` and `push` |
| Challenge: automatic deployment after a successful build | [ci.yml](.github/workflows/ci.yml), jobs `deploy-kind` and `deploy-persistent` |
| Challenge: TLS | [k8s/certificate.yaml](k8s/certificate.yaml), [k8s/ingress.yaml](k8s/ingress.yaml) |
| Problem Statement 2: System Health Monitoring | [system_health.py](scripts/monitoring/system_health.py) |
| Problem Statement 2: Application Health Checker | [app_health.py](scripts/monitoring/app_health.py) |
| Public repository | This one (the PDF also says "private" once; its Access Control section says public) |

## Architecture

```mermaid
flowchart LR
  subgraph CI["GitHub Actions, on push to main"]
    lint[lint] --> push
    build["build, smoke test,<br/>Trivy scan"] --> push["push to GHCR<br/>sha-COMMIT + latest"]
    push --> kind["deploy-kind<br/>temporary cluster"]
    kind -.->|only if KUBE_CONFIG exists| persistent["deploy-persistent"]
  end
  subgraph Cluster["Kubernetes cluster"]
    traefik["Traefik<br/>TLS ends here"] -->|HTTP 4499| svc["Service wisecow"]
    svc --> pod1["Pod"] & pod2["Pod"]
    cm[cert-manager] -->|Secret wisecow-tls| traefik
  end
  client[Client] -->|HTTPS 443| traefik
  client -->|HTTP 80: 301 to HTTPS| traefik
  kind --> Cluster
```

**TLS ends at the ingress.** Traffic from the client to Traefik is encrypted. The hop from Traefik to the pods, inside the cluster, is plain HTTP.

## Repository layout

```text
Dockerfile                  Image definition
wisecow-source/             Upstream app, README and license, unmodified
k8s/                        The app: Deployment, Service, Ingress, certificates, retry
cluster/                    kind and Traefik settings
scripts/install-platform.sh Install Traefik and cert-manager
scripts/deploy.sh           Deploy one exact image and wait until it is ready
scripts/verify.sh           Test HTTPS, cow output and the redirect
scripts/load-test.sh        Send bursts of simultaneous requests
scripts/build.sh, smoke-test.sh, scan.sh, lint.sh
scripts/monitoring/         Problem Statement 2: health check scripts, tests and README
.github/workflows/ci.yml    The Wisecow pipeline; it runs the shell scripts above
.github/workflows/monitoring.yml  Lints and tests scripts/monitoring/
```

## Run it locally

You need Linux (x86-64), Docker, `kubectl` 1.35 or newer, Helm 4, about 2 GiB of free memory, and ports 80 and 443 free.

You also need **kind v0.33.0 or newer**. kind v0.30.0 creates the cluster but fails to load images into it (`unknown containerd config version`). Check with `kind version`; to install v0.33.0:

```bash
curl -fLO https://github.com/kubernetes-sigs/kind/releases/download/v0.33.0/kind-linux-amd64
curl -fsSL https://github.com/kubernetes-sigs/kind/releases/download/v0.33.0/kind-linux-amd64.sha256sum | sha256sum -c
sudo install -m 0755 kind-linux-amd64 /usr/local/bin/kind && rm kind-linux-amd64
```

Then:

```bash
git clone https://github.com/Shravsz/accuknox-devops-assessment.git
cd accuknox-devops-assessment

# 1. Build and test the image
./scripts/build.sh wisecow:local
./scripts/smoke-test.sh wisecow:local

# 2. Create a cluster and load the image into it
kind create cluster --name wisecow --config cluster/kind-config.yaml --wait 120s
kind load docker-image wisecow:local --name wisecow

# 3. Install Traefik and cert-manager, then deploy
./scripts/install-platform.sh
./scripts/deploy.sh wisecow:local

# 4. Test it
./scripts/verify.sh
```

Clean up with `kind delete cluster --name wisecow`.

## Check TLS yourself

```bash
# Save the public CA certificate (not the private key)
kubectl -n wisecow get secret wisecow-tls -o jsonpath='{.data.ca\.crt}' | base64 -d > /tmp/wisecow-ca.crt

# Trusted HTTPS request: shows the certificate details and a cow
curl -v --cacert /tmp/wisecow-ca.crt --resolve wisecow.local:443:127.0.0.1 https://wisecow.local/

# HTTP answers with a permanent redirect to HTTPS
curl -I --resolve wisecow.local:80:127.0.0.1 http://wisecow.local/
```

Without `--cacert` the first request fails, as it should: only clients that choose to trust this CA accept the certificate. To use a browser, add `127.0.0.1 wisecow.local` to `/etc/hosts`; it will show a warning unless you import the CA.

## CI/CD

[ci.yml](.github/workflows/ci.yml) builds and deploys Wisecow. It runs on pull requests and on pushes to `main`, except when the only files changed are in `scripts/monitoring/` or are `monitoring.yml`, because they are not part of the image. [monitoring.yml](.github/workflows/monitoring.yml) lints and tests those files instead. The jobs in `ci.yml`:

| Job | Runs on | What it does |
|---|---|---|
| `lint` | PR and push | hadolint, shellcheck, actionlint, kubeconform |
| `build` | PR and push | Builds the image, smoke tests it, and scans it. Fixable CRITICAL vulnerabilities fail the build; HIGH ones are only reported |
| `push` | push to `main` | Publishes the image that was tested, without rebuilding it, as `sha-<commit>` and `latest` |
| `deploy-kind` | after `push` | Creates a kind cluster, deploys that commit's image, and tests HTTPS, cow output and the redirect |
| `deploy-persistent` | after `deploy-kind` | Deploys to a long-lived cluster, only if the `KUBE_CONFIG` secret exists |

**The kind cluster is temporary.** It lives inside the GitHub runner and is deleted when the job ends. Each time the pipeline runs on `main`, it proves that the published image deploys and works, but it does not leave a running site behind. GitHub's runners cannot reach a cluster on a laptop, and a self-hosted runner on a public repository could let strangers' pull requests run code on it.

To deploy to a real cluster, add a repository secret named `KUBE_CONFIG` with a kubeconfig for it. The cluster must be reachable from the internet and already have cert-manager and Traefik, with the HTTPS redirect from [cluster/traefik-values.yaml](cluster/traefik-values.yaml). **This job has not been tested against a real cluster**, because there isn't one yet.

GitHub Actions are pinned to full commit SHAs. The base image, kind node, and scan and lint tools are pinned by digest. Only the `push` job can write to the registry.

## Design decisions

**The original script, unmodified.** The task is to containerize Wisecow, so the image runs upstream's `wisecow.sh` as it is. The container is built around what the script needs:

- `nc -N` closes the connection once the response is sent; without it, clients can hang. This flag needs `netcat-openbsd`.
- The script creates a FIFO (named pipe) in its working directory. The root filesystem is read-only, so `/work` is a small `emptyDir`, the only place the app can write.
- `tini` runs as PID 1. Without an init the container ignored SIGTERM and was killed after 10 seconds; with one, it stops in about 0.2 seconds.

**One connection at a time, and what the retry does.** The script serves one connection and resets any others. Traefik turns each reset into a 502. A Traefik [retry middleware](k8s/middleware.yaml) sends those requests again. Measured with [scripts/load-test.sh](scripts/load-test.sh) through the HTTPS ingress, 2 replicas on one laptop:

| Simultaneous requests | Retry | Returned a cow | Slowest |
|---|---|---|---|
| 20 | off | 50 of 200 (25%) | 3.2 s |
| 20 | **on** | **200 of 200** | 2.8 s |
| 50 | on | 150 of 150 | 5.1 s |
| 100 | on | 199 of 200 | 6.8 s |

Traefik's default retry made no real difference (27 of 100 at 20 simultaneous requests). It only retries requests that were never sent, and Wisecow resets the connection after that, so the middleware also retries on status 502.

Repeating a request that may already have reached the app is not safe in general: a payment could be taken twice. It is acceptable here because Wisecow only answers simple GET requests and changes nothing. Traefik does not retry POST or PATCH.

**HTTP probes, never `tcpSocket`.** A TCP probe connects and hangs up, which uses up the one waiting response, and the next real client gets an empty reply. The failure thresholds are high because a busy pod can reset a probe too.

**Traefik, not ingress-nginx.** The community ingress-nginx controller was retired in March 2026 and no longer gets security fixes. Traefik is maintained and works with the standard Ingress API.

**A private CA from cert-manager.** `wisecow.local` is not a public domain, so a public CA such as Let's Encrypt cannot issue a certificate for it. cert-manager creates the CA and certificate in the cluster and renews them, so no key is ever in Git.

## Known limitations

- **The retry hides the concurrency limit; it does not remove it.** Requests queue, so they get slower as traffic grows, and some can still fail at around 100 at once.
- **A few requests fail under constant load, even with the retry.** With 4 clients sending requests non-stop, about 0.6% got a 502 (2 of 322). During a rolling update it was about 1% (6 of 614), so updates are not strictly zero-downtime.
- The hop from Traefik to the pods is not encrypted.
- Wisecow's responses have no `Content-Type` header, which is upstream behaviour.
- Debian packages are not pinned to exact versions, because Debian removes old versions from its mirrors.
- Trivy found 0 CRITICAL and 55 HIGH vulnerabilities on 2026-12-24. None of the 55 had a fix available from Debian. New ones appear over time; the `build` job's log has the latest scan.
- The cluster has a single node, so two replicas protect against a pod failure but not a node failure.

## Troubleshooting

| Problem | Check |
|---|---|
| `kind load` says `unknown containerd config version` | kind is too old; install v0.33.0 |
| Cluster creation fails with `port is already allocated` | Something uses port 80 or 443: `sudo ss -ltnp '( sport = :80 or sport = :443 )'` |
| Docker says `permission denied` on its socket | Add yourself to the `docker` group and log in again. Never `chmod 666` the socket |
| `ImagePullBackOff` | For local images, run `kind load` again. For GHCR, the package must be public |
| Pod not Ready | `kubectl -n wisecow describe pods` and `kubectl -n wisecow logs deploy/wisecow` |
| `mkfifo: Permission denied` in the logs | `/work` is not writable; check `fsGroup` and the `emptyDir` |
| Service has no endpoints | `kubectl -n wisecow get endpointslices`; the pod labels must match the Service selector |
| Certificate not Ready | `kubectl -n wisecow describe certificate wisecow-tls` |
| 503 just after a deployment | Traefik needs a few seconds to see new pods; `verify.sh` waits for this |
| CI cannot push to GHCR | In the package's settings, this repository needs the Write role |

## Credits

Wisecow is by [nyrahul](https://github.com/nyrahul/wisecow), under the Apache License 2.0, kept in [LICENSE](LICENSE) and [wisecow-source/LICENSE](wisecow-source/LICENSE).
