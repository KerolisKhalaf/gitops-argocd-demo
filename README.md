# GitOps Delivery Lab

![Kubernetes](https://img.shields.io/badge/Kubernetes-kind-blue?logo=kubernetes)
![GitOps](https://img.shields.io/badge/GitOps-Argo%20CD-orange)
![Kustomize](https://img.shields.io/badge/Manifests-Kustomize-2f74c0)
[![Build and deploy dev](https://github.com/KerolisKhalaf/gitops-argocd-demo/actions/workflows/build-and-deploy-dev.yml/badge.svg)](https://github.com/KerolisKhalaf/gitops-argocd-demo/actions/workflows/build-and-deploy-dev.yml)
[![Promote image to staging](https://github.com/KerolisKhalaf/gitops-argocd-demo/actions/workflows/promote-to-staging.yml/badge.svg)](https://github.com/KerolisKhalaf/gitops-argocd-demo/actions/workflows/promote-to-staging.yml)

A hands-on GitOps project that builds a small Flask app, publishes commit-SHA-tagged container images, and lets Argo CD deploy the version recorded in Git to a local Kubernetes cluster.

> **Portfolio lab, not a production blueprint.** The app and migration are intentionally small. The monitoring stack is tuned for a local `kind` cluster, and notification delivery requires you to provide a private webhook or mail configuration.

## What this project demonstrates

- **CI and CD are separate:** GitHub Actions builds and publishes the image; Argo CD pulls Kubernetes configuration from Git and reconciles the cluster.
- **Environment promotion is reviewable:** dev updates automatically after app changes; a manual workflow promotes a tested image tag to staging.
- **Desired state is observable:** Kustomize, ApplicationSets, AppProjects, sync waves, health checks, and self-healing are exercised on a local `kind` cluster.
- **Operations are included:** Sealed Secrets, Prometheus, Grafana, notification triggers, troubleshooting notes, and interview explanations are documented.

## Architecture

```mermaid
flowchart LR
    Dev[Developer changes app] --> Git[GitHub repository]
    Git -->|app/** on main| CI[GitHub Actions]
    CI -->|build and push short-SHA image| GHCR[GHCR]
    CI -->|commit dev image tag| Git
    Git -->|Argo CD pulls desired state| Argo[Argo CD]
    Argo --> Set[ApplicationSet]
    Set --> DevApp[hello-app-dev]
    Set --> StageApp[hello-app-staging]
    DevApp --> Kind[kind cluster]
    StageApp --> Kind
    Promote[Manual staging promotion] -->|verify image and commit tag| Git
    Chart[Prometheus community Helm chart] --> Argo
    Argo --> Monitor[Prometheus and Grafana]
    Monitor --> Kind
```

The repository is split by **directories**, not separate Git repositories: `app/` contains the application and `config/` contains its desired Kubernetes state. See [Architecture and data flow](docs/architecture.md) for the full explanation.

## Quick start

See the [complete runbook](docs/runbook.md) for prerequisites, GHCR settings, UI access, secrets, workflows, and demos. In brief, with Docker Desktop, `kind`, and `kubectl` ready:

```powershell
kind create cluster --config kind-config.yaml
kubectl create namespace argocd
kubectl apply --server-side --force-conflicts -n argocd `
  -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl wait --for=condition=Ready pods --all -n argocd --timeout=300s
kubectl apply -k argocd
kubectl get applications -n argocd
```

The GHCR package must be public (or have pull credentials configured). The committed SealedSecret is encrypted for its original cluster; on a new cluster, follow the runbook to create a cluster-specific replacement. The app still has a harmless fallback greeting if that optional secret is not available.

## Repository map

| Path | Purpose |
| --- | --- |
| `app/` | Flask routes, dependencies, and Dockerfile |
| `config/base/` | Shared Deployment, Service, and PreSync demo Job |
| `config/overlays/dev/` | Dev namespace, image tag, and optional SealedSecret |
| `config/overlays/staging/` | Staging namespace, replica count, and promoted image |
| `argocd/` | AppProjects, ApplicationSet, platform Applications, and notification config |
| `.github/workflows/` | Build/publish/dev update and manual staging promotion |
| `docs/` | Architecture, runbook, concepts, troubleshooting, and interview guide |

## Explore the project

1. **See GitOps reconciliation:** scale the dev Deployment with `kubectl`; Argo CD self-heals it to the count stored in Git.
2. **Follow CI to dev:** change a file under `app/` and push to `main`; the workflow publishes a short-SHA image and commits the dev tag.
3. **Promote to staging:** after dev is healthy, manually run the promotion workflow with that image tag.
4. **Roll back:** revert the configuration commit that changed the image tag; Argo CD follows the reverted desired state.
5. **Observe and troubleshoot:** use Grafana/Prometheus and the documented notification triggers to inspect application and cluster health.

Detailed commands and expected results are in the [runbook](docs/runbook.md). The [concept guide](docs/concepts.md) explains the differences interviewers commonly ask about, the [troubleshooting guide](docs/troubleshooting.md) records real implementation lessons, and the [interview guide](docs/interview-guide.md) contains truthful, project-specific answers. Use the [portfolio evidence checklist](docs/screenshots/README.md) to prepare screenshots.

## Honest scope and security notes

- This demo uses one Git repository with separate app and config directories; it does not demonstrate a multi-repository setup.
- The PreSync Job prints a message. It is not a real database migration.
- The notification templates are installed, but **no webhook or SMTP credentials are committed or configured by default**. Add a private endpoint before expecting delivery.
- Grafana's chart default password is for this local lab only. Do not reuse it on a shared or production cluster.
- The SealedSecret ciphertext is cluster-key-specific. Back up the sealing key or create a new SealedSecret after replacing the cluster.
- Prometheus retention is one day and storage is ephemeral; cluster monitoring targets unsupported in this local layout are disabled.

## Portfolio evidence

Capture your own screenshots in `docs/screenshots/` (do not use fabricated examples): Argo CD healthy, a deliberate OutOfSync/self-heal moment, dev-to-staging promotion, Grafana dashboards, and a notification after you configure a real test endpoint. Add a short note about one issue you debugged and how you verified the fix.
