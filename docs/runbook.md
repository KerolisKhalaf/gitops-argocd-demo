# Runbook

This guide covers a fresh local `kind` cluster, app access, the CI/CD loop, and the optional notification endpoint. Commands use PowerShell.

## Prerequisites

- Docker Desktop running with Linux containers
- `kind`, `kubectl`, Git, and `gh` (for GitHub workflow dispatch)
- `argocd` CLI for CLI access (optional)
- `kubeseal` only if you want to create a new cluster-specific SealedSecret
- A fork or repository where GitHub Actions can write commits to `main`

Check the local tools:

```powershell
docker --version
kind version
kubectl version --client
git --version
gh --version
```

For app pulls, the GHCR package must be public. For Actions to publish images, `GITHUB_TOKEN` needs the workflow-declared `packages: write` permission, and the repository needs **Write** access under the package's **Manage Actions access** settings. The workflows also need `contents: write` to commit image-tag changes. Do not create a custom token for the workflows.

If you are using a fork, update the repository URL in `argocd/applicationset.yaml` and the allowed source repository in `argocd/appproject-apps.yaml` before bootstrapping. The workflows derive the image package from `GITHUB_REPOSITORY`; ensure the fork's GHCR package is public (or add pull credentials). Confirm the fork's default overlay image is available before its first sync.

## 1. Create the local cluster

The checked-in `kind-config.yaml` defines a control-plane node and a worker:

```powershell
kind create cluster --config kind-config.yaml
kubectl config use-context kind-gitops-demo
kubectl get nodes
```

If the cluster already exists, skip creation and check the active context explicitly:

```powershell
kubectl config current-context
kubectl --context kind-gitops-demo get nodes
```

## 2. Install Argo CD

```powershell
kubectl create namespace argocd
kubectl apply --server-side --force-conflicts -n argocd `
  -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl wait --for=condition=Ready pods --all -n argocd --timeout=300s
```

Server-side apply avoids the client-side annotation-size limit on the Argo CD ApplicationSet CRD.

## 3. Bootstrap GitOps Applications

The project has to be pushed to `main` before Argo CD can read it. Apply the committed bootstrap:

```powershell
kubectl apply -k argocd
kubectl get applications -n argocd
```

Wait for the environment and platform Applications:

```powershell
kubectl get applications -n argocd -w
```

The `monitoring` Application may take several minutes on first install while kind pulls the chart's container images. Verify final status:

```powershell
kubectl get applications -n argocd -o wide
kubectl get pods -n hello-dev -o wide
kubectl get pods -n hello-staging -o wide
kubectl get pods -n monitoring -o wide
```

Expected steady state: `hello-app-dev`, `hello-app-staging`, `sealed-secrets`, and `monitoring` are `Synced` and `Healthy`; app pods and monitoring pods are ready.

## 4. Handle the cluster-bound SealedSecret

`config/overlays/dev/sealedsecret.yaml` contains ciphertext, not a plaintext value. Sealed Secrets ciphertext is tied to both a target name/namespace and the controller's sealing key. A fresh cluster cannot decrypt ciphertext made for another cluster. The Deployment marks the secret reference optional, so the app still runs with `Hello v1` if you skip this step.

After the `sealed-secrets` Application is healthy, install `kubeseal` and generate a replacement for your own cluster:

```powershell
$secret = kubectl create secret generic hello-app-secret `
  --namespace hello-dev `
  --from-literal=APP_GREETING='Hello from my SealedSecret' `
  --dry-run=client -o yaml

$sealed = $secret | kubeseal `
  --controller-name sealed-secrets `
  --controller-namespace sealed-secrets `
  --format yaml

Set-Content -Path config\overlays\dev\sealedsecret.yaml -Value $sealed -Encoding utf8
kubectl apply -f config\overlays\dev\sealedsecret.yaml
kubectl get sealedsecret,secret -n hello-dev
```

Commit and push only the generated SealedSecret manifest, never the plaintext Kubernetes Secret. The encrypted manifest is intended for your own cluster key; regenerate it after replacing the cluster. Back up the controller key if you need to preserve decryptability across cluster recreation.

## 5. Open Argo CD and the application

In one PowerShell window:

```powershell
kubectl port-forward -n argocd service/argocd-server 8080:443
```

Open `https://localhost:8080`. In another window, get the initial admin password and sign in:

```powershell
$password = kubectl -n argocd get secret argocd-initial-admin-secret `
  -o jsonpath="{.data.password}" |
  ForEach-Object { [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($_)) }
argocd login localhost:8080 --username admin --password $password --insecure
argocd app list
argocd app get hello-app-dev
```

For the app's HTTP response:

```powershell
kubectl port-forward -n hello-dev service/hello-app 8081:80
Invoke-WebRequest http://localhost:8081/ | Select-Object -ExpandProperty Content
```

The health endpoint is `http://localhost:8081/healthz`.

## 6. Open Grafana and Prometheus

Forward Grafana:

```powershell
kubectl port-forward -n monitoring service/kube-prometheus-stack-grafana 3000:80
```

Open `http://localhost:3000`. The chart's local demo login is `admin` / `prom-operator`. Do not reuse the chart default on a shared cluster. The Prometheus service name and port can be confirmed with:

```powershell
kubectl get services -n monitoring
kubectl port-forward -n monitoring service/kube-prometheus-stack-prometheus 9090:9090
```

Prometheus keeps one day of metrics in ephemeral storage. Recreating the cluster loses its history.

## 7. Follow the CI-to-dev loop

The build workflow runs on pushes to `main` that change `app/**`, or by manual dispatch. For a real change:

```powershell
# Make and commit an application change first.
git add app
git commit -m "Update greeting"
git push origin main
```

The workflow builds the image, pushes `ghcr.io/<owner>/<repo>:<7-character-sha>`, then commits the tag into `config/overlays/dev/kustomization.yaml`. Config-only commits do not match the `app/**` path filter, preventing a loop.

Watch the workflow in GitHub Actions or with:

```powershell
gh run list --workflow build-and-deploy-dev.yml
```

Then verify the cluster uses the committed tag:

```powershell
kubectl get application hello-app-dev -n argocd -o wide
kubectl get deployment hello-app -n hello-dev `
  -o jsonpath="{.spec.template.spec.containers[0].image}"
```

## 8. Promote the tested image to staging

Only promote after the image is verified in dev. Read the current dev tag from its overlay:

```powershell
$tag = (Select-String -Path config\overlays\dev\kustomization.yaml -Pattern 'newTag:').Line.Split(':')[-1].Trim()
$tag
gh workflow run promote-to-staging.yml --ref main -f "image_tag=$tag"
```

The workflow validates the tag format and verifies that the image exists in GHCR. It then commits the tag to the staging overlay. Watch its run and Argo CD:

```powershell
gh run list --workflow promote-to-staging.yml
kubectl get application hello-app-staging -n argocd -o wide
kubectl get deployment hello-app -n hello-staging `
  -o jsonpath="{.spec.template.spec.containers[0].image}"
```

## 9. Demo drift, rollback, and alerting

### Drift and self-heal

```powershell
kubectl scale deployment hello-app -n hello-dev --replicas=3
kubectl get deployment hello-app -n hello-dev -w
```

Argo CD should restore the replica count from Git. The dev overlay inherits two replicas from the base.

### Rollback through Git

Find the config commit that changed the image tag, then revert and push it:

```powershell
git log --oneline -- config/overlays/dev/kustomization.yaml
git revert <config-commit-sha>
git push origin main
```

Use the SHA for the tag-change commit, not an unrelated app commit. Argo CD then deploys the previous tag recorded by the revert.

### Notification delivery

The repo includes `argocd/notifications-secret.example.yaml`, but it is intentionally excluded from `argocd/kustomization.yaml`. Copy it outside the repository, replace the `.invalid` URL with a Slack Incoming Webhook URL or compatible endpoint, and apply the private copy:

```powershell
Copy-Item argocd\notifications-secret.example.yaml "$env:TEMP\argocd-notifications-secret.yaml"
# Edit the temporary file; do not commit the real URL or token.
kubectl apply -f "$env:TEMP\argocd-notifications-secret.yaml"
```

To test the degraded-health alert, temporarily set staging's image tag to a nonexistent value and push the config change. A broken image can be applied successfully but make the app `Degraded`; the `on-health-degraded` trigger covers this case. Check the Application and your configured endpoint, then revert the test commit promptly to restore service.

The config also defines `on-sync-failed` for failed sync operations. For email instead of a webhook, configure Argo CD Notifications' `service.email`, keep SMTP credentials in the `argocd-notifications-secret`, and change the ApplicationSet subscription service/recipient as described in the official Argo CD Notifications documentation.

## Validate and clean up

Render the local Kustomize resources:

```powershell
kubectl kustomize config\overlays\dev
kubectl kustomize config\overlays\staging
kubectl kustomize argocd
```

Delete the local cluster when finished:

```powershell
kind delete cluster --name gitops-demo
```

This removes all cluster resources, including the cluster-specific Sealed Secrets key and monitoring history.
