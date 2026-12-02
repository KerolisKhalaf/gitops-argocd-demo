# Concepts demonstrated

This guide explains the common GitOps distinctions using this repository's actual resources.

## Declarative vs. imperative

| Declarative | Imperative |
| --- | --- |
| Describe the intended Deployment replicas and image in `config/overlays/*/kustomization.yaml` and the base manifests. | Run `kubectl scale` or `kubectl set image` to change the live cluster directly. |
| Argo CD continuously compares the Git-described state to the cluster. | A one-time command changes the current object but does not record the intent in Git. |

This project uses imperative commands for bootstrap and demos, but Git is the durable desired state for application resources. A direct `kubectl scale` is a deliberate drift experiment, not the normal deployment path.

## Desired state vs. live state; drift vs. self-heal

- **Desired state** is the committed YAML and Kustomize output in Git.
- **Live state** is what the Kubernetes API currently holds.
- **Drift** is a difference between the two, such as manually changing the replica count.
- **Self-heal** is Argo CD applying the Git state again. The ApplicationSet-generated dev and staging Applications both enable automated sync, pruning, and self-healing.

Deleting a resource from the managed overlay is a different case: with pruning enabled, Argo CD removes the live resource that is no longer desired.

## CI vs. CD; push vs. pull

In this project:

- **CI/build side:** GitHub Actions reacts to an app change, builds an image, and pushes it to GHCR. It also writes the new image reference to Git.
- **CD/deploy side:** Argo CD polls/pulls Git and reconciles Kubernetes. The build workflow does not deploy using `kubectl`.
- **Push-based action:** a developer pushes commits to Git; the workflow writes an image-tag config commit.
- **Pull-based deployment:** Argo CD running inside the cluster retrieves the committed desired state and applies it.

This separation means the cluster does not need to accept inbound deployment credentials from the CI runner.

## Sync status vs. health status

Argo CD reports these separately:

- **Synced** means the live resources match the desired Git revision.
- **Healthy** means the resources pass Argo CD's health assessment.

A Deployment with a nonexistent image tag can be successfully created from valid YAML and therefore be `Synced`, while its Pods fail to start and its health becomes `Degraded`. The notification configuration includes both `on-sync-failed` and `on-health-degraded` for this reason.

## Rollback and Git history

The image tag is part of the Kustomize overlay. Reverting the commit that changed the tag restores the prior desired state; Argo CD then deploys that prior image. Git history records who changed the version, what changed, and when. A rollback is a new, auditable commit rather than an undocumented manual mutation.

## Kustomize vs. Helm

- **Kustomize** is used for the app's small, repository-owned manifests. A shared base is reused by dev and staging overlays.
- **Helm** is used for the third-party monitoring stack and Sealed Secrets controller, where upstream charts package many related resources.
- The Argo CD Applications declare the chart and version, so Argo CD renders and reconciles those resources as well.

## Application, ApplicationSet, and AppProject

- An **Application** connects a source (Git path or Helm chart) to a destination namespace/cluster and sync policy.
- An **ApplicationSet** generates the dev and staging Applications from a list of environment/namespace pairs and a common template.
- An **AppProject** constrains which source repositories, destinations, and Kubernetes resource kinds an Application may use.

These are separate tools: the Application describes one deployment, the ApplicationSet creates Applications, and the AppProject is a permission boundary.

## SealedSecret vs. Kubernetes Secret

A normal Kubernetes Secret stores base64-encoded values; base64 is not encryption. A SealedSecret stores ciphertext that only the matching Sealed Secrets controller key can decrypt. The sample app's environment variable is optional, so a cluster without a matching SealedSecret still serves the fallback greeting. Never commit the plaintext Secret or the controller private key.

## Sync waves and hooks

The fake migration Job uses `PreSync` at wave `-1`; the Deployment and Service are normal wave `0` resources. Argo CD waits for the hook Job to complete before continuing the sync. This shows ordering only: the demo Job does not run a real schema migration.

## What this lab does not claim

This is a local learning environment, not a highly available or production-secure platform. It uses a small Flask app, public GHCR image pulls, one-day ephemeral monitoring data, default local Grafana credentials, and an external notification endpoint that must be configured privately. The project demonstrates the GitOps mechanics, not production hardening, durable storage, or a real database migration.
