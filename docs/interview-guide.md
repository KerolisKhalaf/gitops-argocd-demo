# Interview guide

Keep answers grounded in what this repository actually implements. The app and migration are deliberately small; the project demonstrates deployment mechanics rather than production scale.

## 30-second project summary

> I built a local GitOps delivery lab on kind. GitHub Actions builds the Flask app, publishes a short-SHA-tagged image to GHCR, and commits the dev image tag to the config overlay. Argo CD pulls that desired state and deploys it. After checking dev, I can manually promote the same image tag to staging. I also used ApplicationSets, AppProjects, Sealed Secrets, sync hooks, and a Prometheus/Grafana stack to practice day-two operations.

## Likely questions

### 1. What is GitOps, and where is it used here?

Git is the desired-state source for the Kubernetes app. Argo CD in the cluster reads the Kustomize overlays and reconciles live resources to match them; changes are not pushed to the cluster by the image build workflow.

### 2. How is CI different from CD in your design?

GitHub Actions builds and publishes the container and updates the desired image tag in Git. Argo CD handles deployment by pulling that config commit. This keeps build credentials and cluster deployment credentials separate.

### 3. How do you promote a build?

The dev workflow tags an image with the source commit's short SHA and updates the dev overlay. After dev is checked, the manual staging workflow verifies the image is present in GHCR and commits that tag to the staging overlay.

### 4. What happens if someone changes replicas with `kubectl`?

That creates drift because the live Deployment no longer matches Git. Automated sync and self-heal on the generated Application restore the replica count from the overlay/base.

### 5. What is the difference between `Synced` and `Healthy`?

`Synced` means the resources match the desired revision. `Healthy` is Argo CD's assessment of whether those resources are operational. A Deployment can be synced but degraded if its Pods cannot start.

### 6. How do you roll back?

I revert the Git commit that changed the image tag. That creates an auditable desired-state change, and Argo CD reconciles the previous image version back into the cluster.

### 7. Why use Kustomize overlays?

The shared base avoids duplicating Deployment, Service, and hook resources. Dev and staging overlays supply environment-specific namespaces, image tags, and replica counts.

### 8. What does the ApplicationSet add?

It generates the dev and staging Applications from one template and a list of environment/namespace pairs. The generated Applications still point to separate Kustomize paths.

### 9. How are Argo CD permissions scoped?

Each Application uses an AppProject. The app project limits its source repository, dev/staging destinations, and resource kinds. Platform projects separately limit the Sealed Secrets and monitoring sources/destinations.

### 10. How are secrets handled?

The demo greeting is stored as a SealedSecret. Its ciphertext is safe to keep in Git for its bound cluster, but it is not portable across clusters without resealing. Webhook and SMTP credentials are not committed; the notification Secret example is excluded from the bootstrap.

### 11. What does the migration hook do?

It runs a `PreSync` Job at wave `-1` before normal wave `0` resources. The Job only prints a completion message; it is not a real database migration.

### 12. What monitoring did you add?

Argo CD manages the pinned kube-prometheus-stack chart in a dedicated namespace. It includes Prometheus, Grafana, Alertmanager, the Prometheus Operator, kube-state-metrics, and node exporters. For the local lab, metrics retention is one day and storage is ephemeral.

## What I learned / tradeoffs

- A valid manifest sync does not guarantee a healthy workload; sync and health must be checked separately.
- Cluster-bound Sealed Secrets need a key backup or a new ciphertext after cluster replacement.
- AppProject restrictions can reject chart resources outside the intended namespace; the safer fix is to constrain chart values rather than broadly authorize system namespaces.
- Public GHCR access simplifies local pulls but is a deliberate visibility tradeoff.
- The migration Job and app are learning examples, not production data services.
