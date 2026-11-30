# GitOps Argo CD Demo

A complete, minimal GitOps demo that deploys a Flask application to Kubernetes using a local Kind cluster and Argo CD. Kubernetes resources are managed with Kustomize, and Argo CD continuously reconciles the `config/overlays/dev` configuration from Git.

## Overview

The repository demonstrates a standard application delivery flow:

1. Build the Flask application as a container image.
2. Store the image in a container registry.
3. Push Kubernetes configuration to Git.
4. Argo CD detects changes and synchronizes the application.
5. Kubernetes runs the application in the `hello-dev` namespace.

## Architecture

```text
Git repository
  └── config/overlays/dev
        ├── Kustomize dev overlay
        └── references config/base
              ├── Deployment (2 replicas)
              └── ClusterIP Service

Argo CD Application
  └── Synchronizes overlay to the Kind Kubernetes cluster

Kind cluster
  ├── Control-plane node
  └── Worker node
```

The application exposes port `8080` inside the container and is available through a Kubernetes `ClusterIP` Service on port `80`.

## Repository Structure

```text
.
├── app/
│   ├── app.py             # Flask application
│   ├── Dockerfile         # Python/Gunicorn container image
│   └── requirements.txt   # Python dependencies
├── argocd/
│   └── application-dev.yaml
├── config/
│   ├── base/
│   │   ├── deployment.yaml
│   │   ├── kustomization.yaml
│   │   └── service.yaml
│   └── overlays/
│       └── dev/
│           └── kustomization.yaml
└── kind-config.yaml
```

## Application Endpoints

| Endpoint | Description | Response |
|---|---|---|
| `/` | Home endpoint | `Hello v1` |
| `/healthz` | Kubernetes health check | `ok` |

The `/healthz` endpoint is used by both the readiness and liveness probes.

## Prerequisites

Install the following tools before starting:

- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- [Kind](https://kind.sigs.k8s.io/)
- [kubectl](https://kubernetes.io/docs/tasks/tools/)
- [Kustomize](https://kubectl.docs.kubernetes.io/installation/kustomize/) or a recent `kubectl` with built-in Kustomize support
- [Argo CD CLI](https://argo-cd.readthedocs.io/en/stable/cli_installation/) (optional)
- A GitHub account and access to GitHub Container Registry (optional for pushing images)

Verify Docker and Kubernetes tooling:

```powershell
docker --version
kind --version
kubectl version --client
```

## Configuration

Before deploying, replace the `OWNER` placeholders in:

- `argocd/application-dev.yaml`
- `config/base/deployment.yaml`
- `config/overlays/dev/kustomization.yaml`

Replace `OWNER` with the GitHub username or organization that owns this repository and image.

Example:

```yaml
repoURL: https://github.com/my-org/gitops-argocd-demo.git
```

The image declared in the manifests is:

```text
ghcr.io/OWNER/gitops-argocd-demo:latest
```

> [!IMPORTANT]
> Commit and push the configuration before creating the Argo CD `Application`. Argo CD reads configuration from the Git repository, not directly from your local files.

## Quick Start

### 1. Create the Kind cluster

```powershell
kind create cluster --config kind-config.yaml
kubectl cluster-info
kubectl get nodes
```

### 2. Install Argo CD

```powershell
kubectl create namespace argocd
kubectl apply -n argocd `
  -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
```

Wait for the Argo CD components to become ready:

```powershell
kubectl wait --for=condition=available `
  --timeout=300s deployment/argocd-server -n argocd
```

### 3. Build and publish the application image

Log in to GitHub Container Registry:

```powershell
$env:GITHUB_TOKEN | docker login ghcr.io -u OWNER --password-stdin
```

Build and push the image:

```powershell
docker build -t ghcr.io/OWNER/gitops-argocd-demo:v1 app
docker push ghcr.io/OWNER/gitops-argocd-demo:v1
```

Update `config/overlays/dev/kustomization.yaml` to use the published tag, or publish a `latest` tag:

```powershell
docker tag ghcr.io/OWNER/gitops-argocd-demo:v1 ghcr.io/OWNER/gitops-argocd-demo:latest
docker push ghcr.io/OWNER/gitops-argocd-demo:latest
```

If the package is private, configure the `hello-dev` namespace with an image pull secret or make the package accessible in GHCR.

### 4. Deploy the Argo CD Application

Commit and push the repository changes, then apply the manifest:

```powershell
kubectl apply -f argocd/application-dev.yaml
```

Watch the application become healthy:

```powershell
kubectl get application hello-app-dev -n argocd
kubectl get pods,service -n hello-dev
```

With the Argo CD CLI:

```powershell
argocd login localhost:8081 --insecure --username admin
argocd app get hello-app-dev
argocd app sync hello-app-dev
```

## Argo CD Dashboard

Expose the Argo CD API server locally:

```powershell
kubectl port-forward -n argocd service/argocd-server 8081:443
```

Open `https://localhost:8081`.

Retrieve the initial administrator password:

```powershell
kubectl -n argocd get secret argocd-initial-admin-secret `
  -o jsonpath="{.data.password}" | Foreach-Object {
    [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($_))
  }
```

Log in with username `admin` and the returned password.

## Access the Application

Forward the Kubernetes Service to your local machine:

```powershell
kubectl port-forward -n hello-dev service/hello-app 8080:80
```

Test the endpoints:

```powershell
curl http://localhost:8080/
curl http://localhost:8080/healthz
```

## Preview with Kustomize

Render the development overlay without applying it:

```powershell
kubectl kustomize config/overlays/dev
```

The same command can validate that the overlay resolves correctly and generate the final Deployment and Service manifests.

## Run Locally with Docker

```powershell
docker build -t gitops-argocd-demo app
docker run --rm -p 8080:8080 gitops-argocd-demo
```

Open `http://localhost:8080`.

## Run Locally with Python

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r app/requirements.txt
python app/app.py
```

## GitOps Workflow

1. Change application code or Kubernetes configuration.
2. Commit and push changes to the `main` branch.
3. Argo CD detects the Git revision.
4. Automated synchronization applies the change.
5. Kubernetes rolls out a new deployment when the image or configuration changes.

The Argo CD application enables:

- **Automated sync**: Applies changes from Git automatically.
- **Pruning**: Removes resources deleted from Git.
- **Self-healing**: Restores drifted resources to their desired state.
- **Namespace creation**: Creates `hello-dev` when needed.

## Cleanup

Delete the Argo CD application:

```powershell
kubectl delete -f argocd/application-dev.yaml
```

Delete the Kind cluster:

```powershell
kind delete cluster --name gitops-demo
```

## Troubleshooting

### Argo CD application remains out of sync

```powershell
kubectl get application hello-app-dev -n argocd -o yaml
kubectl describe application hello-app-dev -n argocd
```

Confirm that `repoURL`, `targetRevision`, and `path` match the repository.

### Pods cannot start

```powershell
kubectl get pods -n hello-dev
kubectl describe pod -n hello-dev
kubectl logs -n hello-dev -l app.kubernetes.io/name=hello-app
```

Common causes are an incorrect image name, a private GHCR package, or an invalid image tag.

### Health checks fail

Verify that the container listens on `0.0.0.0:8080` and that `/healthz` returns HTTP `200`.
