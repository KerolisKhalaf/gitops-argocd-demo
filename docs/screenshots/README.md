# Portfolio screenshot checklist

Capture real output from your own cluster and GitHub repository. Do not fabricate status screens or include credentials, webhook URLs, tokens, or Secret data.

Suggested files:

| Suggested filename | Evidence |
| --- | --- |
| `argocd-healthy.png` | Argo CD showing dev, staging, monitoring, and Sealed Secrets healthy. |
| `argocd-drift-self-heal.png` | A deliberate replica drift followed by Argo CD restoring the Git-defined count. |
| `github-actions-build.png` | Successful build/publish run and short-SHA image tag. |
| `staging-promotion.png` | Successful manual promotion and the resulting staging Application revision. |
| `grafana-overview.png` | Grafana dashboard with Prometheus data after the monitoring stack is healthy. |
| `notification-delivery.png` | A test alert delivered to your configured test endpoint; redact endpoint identifiers. |

For the drift and broken-image scenarios, restore the desired state immediately after capturing evidence. Prefer showing the Git commit or workflow run that produced each deployment so the screenshots tell a verifiable story.
