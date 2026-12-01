# Render, diff, apply and roll back, by tool

Use the tool the target already uses. Save output under `run/evidence/`. Never save Secret values: check that the diff masks them, and redact before saving if it doesn't.

## Capture the known-good state
```sh
# Image and the digest pods actually run
kubectl get deploy <name> -n <ns> -o jsonpath='{.spec.template.spec.containers[*].image}'
kubectl get pods -n <ns> -l <selector> -o jsonpath='{range .items[*]}{.status.containerStatuses[*].imageID}{"\n"}{end}'
# Resolve a tag to a digest before pinning it
crane digest <registry>/<image>:<tag>        # or: docker buildx imagetools inspect <image>:<tag>
# Revisions
helm history <release> -n <ns> --max 5
argocd app history <app>
kubectl rollout history deploy/<name> -n <ns>
git -C <deploy repo> rev-parse HEAD
terraform state pull | jq '{serial, lineage}'    # serial only; the state itself may hold secrets
```

`run/evidence/rollback-<id>.md`:
```
# Rollback: <id>
Target: <environment / cluster / namespace / workload>
Recorded: <timestamp, time zone>
Known-good: <image>@sha256:<digest>; <helm revision | argocd history id | state serial>; deploy repo <sha>
Restore: `<exact command>`
Confirm: `<command that shows the known-good digest live>`
```

## Render and diff
| Tool | Render | Diff against live / dry run |
|---|---|---|
| Kustomize | `kustomize build <overlay>` | `kubectl diff -k <overlay>`; `kubectl apply --dry-run=server -k <overlay>` |
| Helm | `helm template <release> <chart> -f <values> -n <ns>` | `helm diff upgrade <release> <chart> -f <values> -n <ns>` (helm-diff plugin) |
| Argo CD | `argocd app manifests <app> --revision <rev>` | `argocd app diff <app> --revision <rev>` or `--local <path>` |
| Flux | `kustomize build <path>` | `flux diff kustomization <name> --path <path>` |
| Terraform | `terraform plan -out=<plan>` | `terraform show -no-color <plan>` |
| Plain Kubernetes | the manifest file | `kubectl diff -f <file>`; `kubectl apply --dry-run=server -f <file>` |

Stop and ask when the diff shows any of: a resource deleted, `must be replaced` or `-/+` in a plan, a namespace, volume claim, CRD or DNS record removed, or a change outside the named workload.

## Options that need the human's authority
Never add or turn on without it:
- Argo CD: `automated.prune: true`, `argocd app sync --prune`, `allowEmpty: true`, sync options `Replace=true` or `Force=true`, removing a resources finalizer.
- Flux: `spec.prune: true` on a Kustomization that didn't have it, `spec.force: true`.
- Terraform: `-auto-approve`, `destroy`, `-target` outside a recorded decision, `-lock=false`.
- Kubernetes: `kubectl delete`, `--force --grace-period=0`, `kubectl replace --force`.
- Helm: `--force`, `uninstall`.

## Apply (only when the tier allows)
- GitOps: merge the deploy-repo PR; let the controller sync. To speed it: `argocd app sync <app>` or `flux reconcile kustomization <name> --with-source`, without prune.
- Helm: `helm upgrade <release> <chart> -f <values> -n <ns> --atomic --timeout 10m`.
- Terraform: `terraform apply <plan>` (the saved plan, nothing else).

## Watch health
```sh
kubectl rollout status deploy/<name> -n <ns> --timeout=5m
argocd app wait <app> --health --sync --timeout 600
flux get kustomizations <name>
kubectl get pods -n <ns> -l <selector> -o custom-columns=NAME:.metadata.name,RESTARTS:.status.containerStatuses[*].restartCount
kubectl get events -n <ns> --sort-by=.lastTimestamp | tail -20
```

## Roll back
- GitOps source exists: revert the deploy-repo commit (or pin the known-good digest) and sync. A `kubectl rollout undo` or `helm rollback` alone gets reverted by the next sync.
- Helm without GitOps: `helm rollback <release> <revision> -n <ns> --wait`.
- Argo CD with auto-sync off: `argocd app rollback <app> <history id>`.
- Terraform: revert the config commit, plan, read the plan, apply the saved plan.

Then run the recorded **Confirm** command and save its output next to the rollback file.
