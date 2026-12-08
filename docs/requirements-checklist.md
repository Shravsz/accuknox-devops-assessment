# Problem Statement 1 checklist

Source: local AccuKnox assessment PDF. Problem Statement 2 is outside scope.

## Mandatory requirements

- [x] Preserve the original Wisecow source and Apache-2.0 license.
- [x] Provide a Dockerfile for the Wisecow application.
- [x] Provide Kubernetes Deployment and Service manifests.
- [x] Provide a GitHub Actions workflow that builds and pushes an image after commits to main.
- [x] Verify Docker image build and runtime on the host (three repeated requests, cow, health, UID, logs).
- [ ] Verify Kubernetes deployment and Service reachability on Minikube.
- [ ] Verify equivalent deployment and Service behavior in the temporary hosted Kind cluster (workflow prepared; live run pending).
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
- [ ] Verify trusted HTTPS and a real image update in temporary Kind (workflow prepared; live run pending). This is not persistent CD.

## Submission and access control

- [x] Keep the original assessment PDF out of Git and Docker build context (Git ignore checked; Docker build context small).
- [x] Exclude credentials, kubeconfig, and private key material.
- [ ] Decide final repository visibility with the assessor: PDF says both private and public.
- [x] Push to the existing repository with explicit user authorization; visibility was not changed (GitHub reports public).
- [ ] Supply actual CI, deployment, HTTP, and HTTPS evidence.
