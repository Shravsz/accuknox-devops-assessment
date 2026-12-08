# Troubleshooting

## Docker works in Ubuntu terminal but not the Codex sandbox

The restricted sandbox did not expose `/var/run/docker.sock`, but authorized host execution reached Docker Engine 29.8.1 and built/tested the image. If ordinary host commands fail, run `docker info` in the normal terminal. Do not loosen socket permissions with `chmod 666`.

## Minikube cannot start

Check `free -h`, `docker info`, and `minikube status`. Start only with at least 4 GiB available RAM. Do not kill unrelated processes. Use `minikube logs` for details. Disk and CPU are sufficient according to the latest local checks. The documented `v1.36.0` Kubernetes selection keeps the user-reported `kubectl v1.35.11` within one minor version of the cluster.

## Pod is not ready

Run `kubectl -n wisecow get pods -o wide`, `kubectl -n wisecow describe pod <pod>`, and `kubectl -n wisecow logs deployment/wisecow`. The production adapter needs `fortune`, the `fortunes-min` database, `cowsay`, and `socat`. The preserved upstream script also needs netcat. Confirm `/tmp` is writable and HTTP `/healthz` succeeds. An early image lacked the fortunes database and emitted `No fortunes found`; a later image fixed this.

## Service has no endpoints

Run `kubectl -n wisecow get endpoints wisecow` and `kubectl -n wisecow get pods --show-labels`. The Service selects `app.kubernetes.io/name=wisecow`.

## HTTPS fails

Check `minikube addons list`, `kubectl -n wisecow get ingress,secret`, and `kubectl -n ingress-nginx get pods`. Run `./scripts/verify-https.sh`. Do not use `curl -k` as proof of certificate trust. The script uses `--cacert tls/wisecow.crt` and a host/IP override. The self-signed certificate expires after 30 days; renew it by moving the existing local files to a private backup location, then rerun the creation script. Do not commit keys.

## CI cannot push to GHCR

Confirm repository Actions are enabled and the workflow has `packages: write`. Inspect the failing Actions job log. Publishing works only after the remote exists and the workflow runs there. The tag is `sha-<full commit SHA>`.

## Local CD does not run

Check `systemctl --user status wisecow-cd.timer`, `journalctl --user -u wisecow-cd.service -n 50`, `gh auth status`, `gh auth refresh -s read:packages`, and `minikube status`. The user timer is active only during a normal user session unless lingering is explicitly enabled; this project does not enable lingering automatically. Run `./scripts/cd-poll.sh` manually to inspect one poll.

## Temporary Kind test returns HTTP 503 just after a rollout

The Service EndpointSlice and Ingress controller update asynchronously. A Ready Pod and successful `kubectl rollout status` do not guarantee that the next request through Ingress will succeed instantly. The integration script waits up to one minute for the new Pod IP to appear in the EndpointSlice and for trusted HTTPS to return Wisecow content. Check the workflow's safe diagnostics and the Ingress controller Pod if that bound is exceeded. A failed run is not evidence of a successful HTTPS test.
