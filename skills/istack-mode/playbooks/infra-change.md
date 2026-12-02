# Playbook: infra-change

Deploy configuration, GitOps manifests, clusters, DNS, cloud resources.
**Default tier:** T3 for production and shared infrastructure, T2 for an isolated staging target.

1. **Charter** naming the exact target, the rollback, and the blast radius.
2. **Prepare** the change with `deploy-safely`: one workload at a time, rendered vs live diff, known-good rollback digest.
3. **Review** with `review-change`; add `security-check` for access, network or secrets changes.
4. **Apply** within the tier. At T3, stop with the change staged and the exact apply and rollback commands in `blocked`.
5. **Prove it live** and record the verdict. Roll back on `NOT VERIFIED`.

**Exit:** the change is applied and verified, or staged with exact apply and rollback commands.
