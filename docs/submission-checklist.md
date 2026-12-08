# Final submission checklist and evidence

Complete these only after the laptop has at least 4 GiB **available** RAM, Minikube is installed, and the remote repository has been approved. Keep screenshots free of tokens, private keys, kubeconfig, and other secrets.

- [ ] Install the checksum-verified Minikube binary and record `minikube version`.
- [ ] Start Minikube, enable the ingress add-on, and record `kubectl get nodes -o wide`.
- [ ] Run `./scripts/deploy-local.sh wisecow:local`; capture pods Ready, Deployment rollout, Service and endpoints.
- [ ] Use a port-forward to capture an actual HTTP response with the ASCII cow; capture `kubectl -n wisecow logs deployment/wisecow`.
- [ ] Run `./scripts/create-tls.sh` and `./scripts/verify-https.sh`; capture the successful HTTPS request and certificate hostname/expiry, **never** the private key or Secret contents.
- [ ] Approve and create the private GitHub remote, push `main`, then capture the successful Actions build/test/publish jobs and the GHCR `sha-<commit>` tag.
- [ ] Run `./scripts/cd-poll.sh` manually after a successful push; capture the actual image on the Deployment and successful rollout. Optionally approve and enable the user timer, then push a second change and capture automatic CD evidence.
- [ ] Review the repository visibility requirement with the assessor: the assessment mentions both private and public access. Make it public only after explicit approval.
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
