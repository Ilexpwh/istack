# SkillEvaluator gate

CI runs [NVIDIA SkillEvaluator](https://github.com/NVIDIA/SkillEvaluator) Tier 1 (`--no-llm`) on every skill: schema, quality, security (SkillSpector, Gitleaks, Bandit), PII, licence, Unicode and harness checks. A skill fails the job on any blocking finding.

## Baselines

`baselines/<skill>.yaml` holds the SkillSpector findings that were read in context and judged safe for that skill, one narrow rule per finding with its reason. Most are text that forbids or detects a risky command, which the static patterns can't tell from text that runs it. The full review is in [docs/skillevaluator/istack-security-triage.csv](../../docs/skillevaluator/istack-security-triage.csv).

Rules for changing them:

- One file per skill, applied only to that skill, so a rule never silences the same pattern elsewhere.
- Match the rule ID, the file and, where the finding text is specific, a message glob. Write the glob with a bracket class (`*reset --har[d]*`) so the baseline file doesn't itself contain the text that triggers the scanner.
- Every rule needs a `reason` that says why the hit is safe. A new finding gets a rule only after someone reads it in context; otherwise fix the skill.
- A change to this folder is a change to what the gate accepts. Review it as carefully as a change to a skill.

Run it locally (Python 3.12 or later):

```sh
python -m pip install "skillevaluator @ git+https://github.com/NVIDIA/SkillEvaluator@38ff45ea3e78c87f7f55db996a69ad239ee9cc88"
skillevaluator tier1 skills/land --no-llm --skillspector-baseline evals/skillevaluator/baselines/land.yaml
```
