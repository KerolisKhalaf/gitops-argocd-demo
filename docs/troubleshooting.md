# Troubleshooting

Start with Argo CD's Application status and Kubernetes events before changing manifests:

```powershell
kubectl get applications -n argocd -o wide
kubectl describe application hello-app-dev -n argocd
kubectl get events -n hello-dev --sort-by=.lastTimestamp
```

## Application is OutOfSync

Confirm the commit exists on the branch/path the Application watches:

```powershell
git status --short --branch
git log -1 --oneline
kubectl get application hello-app-dev -n argocd -o yaml
```

The ApplicationSet watches `main` and selects `config/overlays/dev` or `config/overlays/staging`. A local edit that has not been pushed is not desired state from Argo CD's point of view.

## Application is Synced but Degraded

Inspect the Deployment, Pods, and recent events:

```powershell
kubectl get deployment,pods -n hello-dev -o wide
kubectl describe pod -n hello-dev <pod-name>
kubectl get events -n hello-dev --sort-by=.lastTimestamp
```

For `ImagePullBackOff`/`ErrImagePull`, verify the exact image tag in the overlay exists in GHCR and the package is public (or the namespace has a registry pull Secret). For a bad tag used in the notification demo, revert the test commit after observing the degraded state.

## GHCR publishing fails with `denied`

Check all of these:

1. The workflow declares `packages: write` and the repository Actions setting allows it.
2. The package's **Manage Actions access** grants this repository **Write** access.
3. The image/package name matches `ghcr.io/<owner>/<repo>`.
4. The GHCR package visibility permits the kind cluster to pull the image.

Workflow YAML permissions do not override a package-level Actions access restriction.

## PreSync migration Job fails

The Job is intentionally simple. Inspect its Pod and log:

```powershell
kubectl describe job demo-migration -n hello-dev
kubectl logs job/demo-migration -n hello-dev
```

The Job should print `Demo migration complete`. If a hook Job from a prior attempt is present, Argo CD's `BeforeHookCreation` policy replaces it on a subsequent sync.

## SealedSecret does not create its Secret

Check controller health and whether the manifest is encrypted for this cluster, namespace, and name:

```powershell
kubectl get pods -n sealed-secrets
kubectl get sealedsecret,secret -n hello-dev
kubectl logs deployment/sealed-secrets -n sealed-secrets
```

The repository's example ciphertext is cluster-key-specific. Re-seal the desired Secret with the active controller after recreating the cluster. Do not put plaintext Secret YAML into Git.

## Monitoring Application is OutOfSync or Degraded

```powershell
kubectl describe application monitoring -n argocd
kubectl get pods,services -n monitoring -o wide
kubectl get events -n monitoring --sort-by=.lastTimestamp
```

First install can take several minutes while kind pulls images. Check available disk/memory and image-pull events. The `monitoring-platform` AppProject intentionally keeps the chart in `monitoring`; if a chart setting introduces resources in another namespace, correct the chart values rather than broadly granting this Application access to system namespaces.

## Grafana is unavailable

Check the pod and Service, then create the local port-forward:

```powershell
kubectl get pods,services -n monitoring
kubectl port-forward -n monitoring service/kube-prometheus-stack-grafana 3000:80
```

Visit `http://localhost:3000`. The chart's demo credentials are `admin` / `prom-operator`; they are not suitable for a shared cluster.

## Notification is not delivered

The repository installs triggers and templates but intentionally does not apply the Secret example. Check whether a notifier is configured:

```powershell
kubectl get secret argocd-notifications-secret -n argocd `
  -o jsonpath="{.data.notifiers\.yaml}"
kubectl logs deployment/argocd-notifications-controller -n argocd --since=10m
```

Use a private copy of `argocd/notifications-secret.example.yaml`, replace the placeholder endpoint, and apply it. Do not commit the real webhook URL or credentials. A broken image usually causes a `Degraded` health status after a successful sync, so confirm the `on-health-degraded` trigger as well as `on-sync-failed`.

## Argo CD says a resource or namespace is not permitted

The Application's AppProject is enforcing its source, destination, and resource allowlists. Check the Application's `project` and inspect the corresponding file under `argocd/appproject-*.yaml`. Prefer changing the chart/application to fit its intended namespace boundary instead of granting broad cluster permissions.

## Lessons from this implementation

- **GHCR `denied` even with `packages: write`:** the package also needed to grant the repository **Write** access under **Manage Actions access**. Workflow-token permissions and package-level Actions access are separate controls.
- **Argo CD CRD apply hit an annotation-size limit:** install the Argo CD manifest with server-side apply, as shown in the runbook.
- **Monitoring chart attempted to manage `kube-system` Services:** the `monitoring-platform` AppProject intentionally only targets `monitoring`; the chart values disable those optional components instead of broadening the app's system-namespace access.
- **Prometheus Operator chart rendering required a TLS Secret when its admission webhook was disabled:** the local values disable both the unused webhook and its TLS endpoint. Do not copy this local setting into a production design without assessing the admission and security requirements there.
