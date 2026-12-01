# Supply chain and CI

Run this when a diff changes dependency manifests, lockfiles, container files, build scripts or CI workflows.

**The rule:** a mutable or vulnerable dependency is not a finding by itself. Show who can influence what gets built or run, which job or user consumes it, and which boundary follows (secrets read, code shipped in a release, a write to the default branch). Without that chain it is a hardening note.

Set `BASE` and `HEAD` as in `secrets.md`.

## 1. Where dependencies come from

Risk: a resolver picks a package from a source the project didn't intend, such as a public registry serving a name the team uses privately, a fallback index, a git branch or a raw tarball URL.

```sh
git diff "$BASE" "$HEAD" -- '*requirements*.txt' pip.conf setup.cfg pyproject.toml | grep -nE 'extra-index-url|index-url|git\+|https?://'
git diff "$BASE" "$HEAD" -- .npmrc '*package.json' | grep -nE 'registry|git\+|github:|https?://|file:'
git diff "$BASE" "$HEAD" -- '*lock*' | grep -nE '^\+.*(resolved|source|url)' | head -50
```

Check:
- Private package names are tied to the private registry (a scoped registry entry, an index used alone instead of `--extra-index-url` next to the public one).
- New `resolved` URLs point to the same registry hosts as before. A new host, a git URL or a tarball URL needs a reason.
- The lockfile is committed, changed together with the manifest, and installed in CI in strict mode (`npm ci`, `pnpm install --frozen-lockfile`, `pip install --require-hashes`, `cargo build --locked`).
- New packages with install scripts run code on every developer and CI machine: `npm query ":attr(scripts, [postinstall])"` lists them for npm.

## 2. Known vulnerabilities

```sh
npm audit --omit=dev --audit-level=high      # or: pnpm audit --prod / yarn npm audit
pip-audit -r requirements.txt
osv-scanner scan source -r .                 # older versions: osv-scanner -r .
govulncheck ./...                            # reports only vulnerable functions the code calls
cargo audit
```

These tools send the dependency list to a public advisory service. If private package names must not leave the machine, use the tool's offline database mode or skip it and say so.

For each hit, answer before reporting: is the vulnerable function called, on which path, and does a lower-trust actor control its input? A critical CVE in a dev-only test helper is usually a hardening note. A moderate one in the request parser on the public path may be a real finding.

## 3. Mutable build inputs

```sh
grep -rnE 'uses:[[:space:]]*[^ #./][^ #]*@' .github/workflows | grep -vE '@[0-9a-f]{40}'
grep -rnE '^[[:space:]]*FROM[[:space:]]' --include='*Dockerfile*' . | grep -v '@sha256:'
grep -rnE 'curl[^|]*\|[[:space:]]*(ba)?sh|wget[^|]*\|[[:space:]]*(ba)?sh' .github scripts Makefile 2>/dev/null
```

The first line lists third-party actions referenced by tag or branch instead of a full commit SHA. A tag can be moved by whoever controls that action's repository. It becomes a finding when that action runs in a job holding secrets or write permissions. Container images by tag and `curl | sh` installers follow the same logic.

## 4. Untrusted code in a privileged workflow

```sh
grep -rnE 'pull_request_target|workflow_run|issue_comment' .github/workflows
```

For each hit, read the job:
- Does it check out the pull request's head (`ref: ${{ github.event.pull_request.head.sha }}` or similar) and then build, test or run scripts from it? Then a fork author's code runs with the base repository's secrets and token.
- Does a `workflow_run` job download artifacts from a run that untrusted pull requests can trigger, and then execute or publish them?
- Does a self-hosted runner serve a public repository? Fork code can persist on the machine.

## 5. Attacker-controlled expressions

```sh
grep -rnE '\$\{\{[^}]*github\.(event\.(issue|pull_request|comment|review|review_comment|head_commit|commits|discussion)|head_ref)' .github/workflows
```

A pull request title, branch name, issue body or commit message written into a `run:` script through `${{ }}` is pasted into the shell before it runs. Anyone who can open a pull request or issue can inject commands. The fix is to pass the value through `env:` and quote the variable in the script.

## 6. Cache and artifact poisoning

A job that untrusted code can run writes a cache or artifact that a privileged job later restores and executes or releases. Check cache keys shared between pull request jobs and release jobs, and whether the release step checks the artifact's digest against the build that produced it rather than finding it by name.

## 7. Token and credential scope

```sh
grep -rnE 'permissions:|id-token:|contents:[[:space:]]*write|secrets\.' .github/workflows
```

- A workflow with no `permissions:` block gets the repository's default token permissions. The default is a repository or organisation setting outside the code, so the candidate is `needs_validation`; the owner can read it with `gh api repos/<owner>/<repo>/actions/permissions/workflow`.
- `id-token: write` lets the job request cloud credentials; it should appear only in jobs that deploy.
- Long-lived cloud keys stored as CI secrets are a hardening note when short-lived federated credentials are available, and a finding only when an untrusted job can read them.

## Writing it up

Each candidate still needs the five parts:
- **Actor:** fork author, anyone who can open an issue, a package publisher, whoever can claim a public package name.
- **Input:** branch name, PR title, package version, action tag, cache entry.
- **Control:** pinning, review, permission narrowing, environment protection.
- **Boundary:** untrusted contribution to a privileged job, or a public registry to the build.
- **Result:** secret read, code in a release, a push to the default branch.

Branch protection, environment approvals, runner isolation and registry settings live outside the repository. When the verdict depends on them, use `needs_validation` and name the exact setting.
