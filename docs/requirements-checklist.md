# Problem Statement 1 checklist

Source: local AccuKnox assessment PDF. Problem Statement 2 is outside scope.

## Mandatory requirements

- [x] Preserve the original Wisecow source and Apache-2.0 license.
- [x] Provide a Dockerfile for the Wisecow application.
- [x] Provide Kubernetes Deployment and Service manifests.
- [x] Provide a GitHub Actions workflow that builds and pushes an image after commits to main.
- [x] Verify Docker image build and runtime on the host (three repeated requests, cow, health, UID, logs).
- [ ] Verify Kubernetes deployment and Service reachability on Minikube.
- [x] Verify equivalent Deployment, Ready Pod, Service EndpointSlice, and HTTP responses in temporary hosted Kind (run 48111788040).
- [x] Verify a successful GitHub Actions build/test and publish job on `main` (run 48106000636).
- [x] Independently pull the GHCR commit-tagged image anonymously and pass the repeated-request container smoke test.
- [x] Install official checksum-verified Minikube v1.39.0 in the user-local bin directory (cluster not started).
- [x] Push to the existing user-created GitHub repository; remote ref and file listing verified.

## Challenge goals

- [x] Implement a pull-based local continuous deployment design and timer configuration (not activated).
- [x] Implement Ingress and local TLS generation/verification scripts.
- [x] Generate and verify a local self-signed certificate with a DNS SAN; keep its private key outside Git.
- [ ] Activate the CD timer and verify an automatic image rollout after a successful build.
- [ ] Verify HTTPS to the Minikube Ingress with the locally trusted certificate.
- [x] Verify trusted HTTPS and a real CI-image update with a new Pod in temporary Kind (run 48111788040). This is not persistent CD.

## Submission and access control

- [x] Keep the original assessment PDF out of Git and Docker build context (Git ignore checked; Docker build context small).
- [x] Exclude credentials, kubeconfig, and private key material.
- [ ] Decide final repository visibility with the assessor: PDF says both private and public.
- [x] Push to the existing repository with explicit user authorization; visibility was not changed (GitHub reports public).
- [x] Supply actual CI, temporary Kind deployment, HTTP, HTTPS, and image-rollout evidence in GitHub Actions logs and job summary.
