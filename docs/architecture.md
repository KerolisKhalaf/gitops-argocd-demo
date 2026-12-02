# Architecture and data flow

## At a glance

This project uses one GitHub repository with distinct application and configuration directories. Git is the desired-state store for Kubernetes resources. GitHub Actions produces container images, while Argo CD continuously pulls configuration and reconciles the local `kind` cluster.

```mermaid
flowchart TD
    AppChange[Push under app/ to main] --> Workflow[build-and-deploy-dev workflow]
    Workflow --> Image[Build image tagged with short commit SHA]
    Image --> Registry[GHCR]
    Workflow --> DevConfig[Update config/overlays/dev image tag]
    DevConfig --> Git[Commit config to main]
    Git --> Argo[Argo CD detects Git revision]
    Argo --> AppSet[ApplicationSet list generator]
    AppSet --> Dev[hello-app-dev, 2 replicas]
    AppSet --> Staging[hello-app-staging, 1 replica]
    Dev --> Cluster[kind cluster]
    Staging --> Cluster
    Dev --> Promotion[Manual promotion after dev verification]
    Promotion --> StageConfig[Update staging image tag]
    StageConfig --> Git
    Helm[Prometheus Community Helm repository] --> MonitorApp[monitoring Application]
    Argo --> MonitorApp
    MonitorApp --> Monitoring[Prometheus, Grafana, Alertmanager, exporters]
    Monitoring --> Cluster
```

## End-to-end delivery

1. A developer pushes an application change under `app/` to `main`.
2. `.github/workflows/build-and-deploy-dev.yml` builds the image and tags it with the first seven characters of the triggering commit SHA.
3. The workflow publishes that immutable tag to `ghcr.io/keroliskhalaf/gitops-argocd-demo`.
4. The same workflow updates the dev Kustomize overlay and commits that desired-state change to `main`. The workflow only runs on app-path pushes (or manual dispatch), so its config-only commit does not create an infinite workflow loop.
5. Argo CD reads the new Git revision. The ApplicationSet generates one Application per environment, each pointing at its Kustomize overlay.
6. Argo CD syncs dev automatically. After a person checks dev, the manual staging workflow verifies the selected GHCR image exists, changes the staging overlay, and commits the promotion.
7. Argo CD observes the staging tag commit and deploys that same image to staging.

The build workflow does not call `kubectl` or push changes directly to the cluster. The desired image tag is committed first; Argo CD performs deployment from the Git source.

## Components and responsibilities

| Component | Responsibility in this repository |
| --- | --- |
| Flask app | `/` returns `APP_GREETING` or the fallback `Hello v1`; `/healthz` is used by Kubernetes probes. |
| Dockerfile | Builds the app image and labels it with the source repository URL. |
| Kustomize base | Defines a Deployment, ClusterIP Service, and fake PreSync Job shared by dev and staging. |
| Kustomize overlays | Select namespaces, image tags, and environment-specific replica count/resources. |
| ApplicationSet | Uses a list generator to create `hello-app-dev` and `hello-app-staging` from the two overlays. |
| AppProjects | Restrict source repositories, destinations, and resource kinds for app, Sealed Secrets, and monitoring apps. |
| Sealed Secrets | Keeps the demo greeting encrypted in Git; the controller decrypts it only with the matching cluster key. |
| PreSync Job | Demonstrates ordering: Argo CD runs the fake migration at sync wave `-1` before normal wave `0` resources. |
| GitHub Actions | Builds/publishes the app image, updates dev, and offers a manual staging promotion. |
| kube-prometheus-stack | Runs Prometheus, Grafana, Alertmanager, Prometheus Operator, kube-state-metrics, and node exporters in `monitoring`. |
| Argo CD Notifications | Defines webhook templates for sync failure and degraded health; a private notifier endpoint is optional setup. |

## Bootstrap and reconciliation

Argo CD itself is installed once by an operator using the official install manifest. `kubectl apply -k argocd` is the bootstrap for this lab: it creates namespaces, AppProjects, the ApplicationSet, the Sealed Secrets Application, the monitoring Application, and notification configuration. After bootstrap, the generated app and platform Applications reconcile from their declared sources.

The two app Applications use automated sync with pruning and self-healing. A Git change updates desired state; a manual cluster edit creates drift and is reverted by Argo CD. Sync status answers whether the live resources match Git; health status answers whether Argo CD considers the resulting resources operational. These are separate signals.

## Sync ordering

`config/base/migration-job.yaml` is annotated as an Argo CD `PreSync` hook at wave `-1`. The Deployment and Service are ordinary wave `0` resources. Argo CD waits for the hook Job to complete before applying the application resources. The Job only prints `Demo migration complete`; it does not connect to a database.

## Permissions and boundaries

- `hello-apps` is limited to this repository, the `hello-dev`/`hello-staging` namespaces, and the app's required resource kinds.
- `sealed-secrets-platform` is limited to the Sealed Secrets chart and its dedicated namespace, with the CRD and RBAC resources it needs.
- `monitoring-platform` is limited to the Prometheus Community chart and `monitoring` destination. It allows cluster CRDs and RBAC needed by the chart and namespaced resources inside that isolated namespace.
- The notification Secret example is not part of `argocd/kustomization.yaml`; endpoint URLs and credentials are deliberately supplied out of band.

## Local-lab tradeoffs

- The repo is public and the GHCR package must be public for unauthenticated kind pulls, unless registry credentials are configured separately.
- Monitoring has one-day retention, ephemeral storage, and a local resource budget; it is not sized or secured for production.
- The Prometheus Operator admission webhook and some control-plane/system-component monitors are disabled to keep the chart inside the demo's permissions and kind topology.
- The committed SealedSecret belongs to the cluster key for which it was sealed. A new cluster must create its own ciphertext.
