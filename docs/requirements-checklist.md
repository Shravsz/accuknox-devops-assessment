# Problem Statement 1 checklist

Source: local AccuKnox assessment PDF. Problem Statement 2 is outside scope.

## Mandatory requirements

- [x] Preserve the original Wisecow source and Apache-2.0 license.
- [x] Provide a Dockerfile for the Wisecow application.
- [x] Provide Kubernetes Deployment and Service manifests.
- [x] Provide a GitHub Actions workflow that builds and pushes an image after commits to main.
- [x] Verify Docker image build and runtime on the host (three repeated requests, cow, health, UID, logs).
- [ ] Verify Kubernetes deployment and Service reachability on Minikube.
- [ ] Verify a successful GitHub Actions run and GHCR image push.
- [ ] Create a remote GitHub repository after approval.

## Challenge goals

- [x] Implement a pull-based local continuous deployment design and timer configuration (not activated).
- [x] Implement Ingress and local TLS generation/verification scripts.
- [x] Generate and verify a local self-signed certificate with a DNS SAN; keep its private key outside Git.
- [ ] Activate the CD timer and verify an automatic image rollout after a successful build.
- [ ] Verify HTTPS to the Minikube Ingress with the locally trusted certificate.

## Submission and access control

- [x] Keep the original assessment PDF out of Git and Docker build context (Git ignore checked; Docker build context small).
- [x] Exclude credentials, kubeconfig, and private key material.
- [ ] Decide final repository visibility with the assessor: PDF says both private and public.
- [ ] Publish remote repository only after user approval.
- [ ] Supply actual CI, deployment, HTTP, and HTTPS evidence.
