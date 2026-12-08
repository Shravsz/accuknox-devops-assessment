# Final submission checklist and evidence

Complete the remaining cluster items after the laptop has at least 4 GiB **available** RAM. Minikube is installed and the user-created remote is connected. Keep screenshots free of tokens, private keys, kubeconfig, and other secrets.

The separate GitHub-hosted Kind workflow provides Kubernetes integration evidence without starting local Minikube. Capture [successful run 48111788040](https://github.com/Shravsz/accuknox-devops-assessment/actions/runs/48111788040) and its job summary: Ready node, Deployment/Pod/Service/EndpointSlice, HTTP requests, certificate trust and hostname, HTTPS response, actual CI-image update, new Pod, post-rollout HTTPS response, and cluster cleanup. Its temporary cluster does not replace a persistent deployment demonstration.

- [x] Capture the successful hosted Kind run and CI-image rollout evidence.

- [x] Install the checksum-verified Minikube binary and record `minikube version` (v1.39.0).
- [ ] Start Minikube, enable the ingress add-on, and record `kubectl get nodes -o wide`.
- [ ] Run `./scripts/deploy-local.sh wisecow:local`; capture pods Ready, Deployment rollout, Service and endpoints.
- [ ] Use a port-forward to capture an actual HTTP response with the ASCII cow; capture `kubectl -n wisecow logs deployment/wisecow`.
- [ ] Run `./scripts/create-tls.sh` and `./scripts/verify-https.sh`; capture the successful HTTPS request and certificate hostname/expiry, **never** the private key or Secret contents.
- [x] Push `main` to the existing repository and capture the successful initial Actions build/test/publish run. Its visibility is currently public and was not changed.
- [x] Independently pull and smoke-test the initial GHCR `sha-<commit>` tag; anonymous pull currently works.
- [ ] Run `./scripts/cd-poll.sh` manually after a successful push; capture the actual image on the Deployment and successful rollout. Optionally approve and enable the user timer, then push a second change and capture automatic CD evidence.
- [ ] Review the repository visibility requirement with the assessor: the assessment mentions both private and public access. The user-created repository currently reports public; do not alter its visibility without authorization.
- [ ] Include the repository URL and screenshots in the final submission. Do not publish the assessment PDF, TLS files, Docker credentials, kubeconfig, or GitHub tokens.

Suggested safe evidence commands:

```bash
kubectl get nodes -o wide
kubectl -n wisecow get deployment,pods,service,ingress,endpoints -o wide
kubectl -n wisecow rollout status deployment/wisecow
kubectl -n wisecow get deployment wisecow -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'
openssl x509 -in tls/wisecow.crt -noout -subject -dates -ext subjectAltName
./scripts/verify-https.sh
gh run list --repo Shravsz/accuknox-devops-assessment --workflow ci.yml --limit 3
```
