# Contributing

Thanks for helping. This pack stays small on purpose, so the bar for adding things is evidence.

## What gets in
- **A fix for an observed failure.** Describe the run: the request, what the agent did, what you had to correct. Repeated corrections are the strongest signal. Use the "Skill gap" issue form.
- **A sharper skill.** Shorter, clearer, or better at routing, with the routing cases to prove it.
- **Host support.** Packaging or hook adapters for another agent, with a native validation record.

## What usually doesn't
- A new skill whose behaviour can be composed from existing skills or a playbook step.
- Prose that restates what the model already does well. If deleting a line doesn't change a decision, delete it.
- Rules justified only by one model's quirk. Write the procedure, not the workaround.

Rejected ideas are recorded in [`.out-of-scope/`](.out-of-scope/) so they aren't re-proposed. See [SCOPE.md](SCOPE.md).

## Adding or changing a skill
1. Follow [docs/authoring.md](docs/authoring.md).
2. Add `evals/routing/cases/<skill>.jsonl` with ≥3 prompts that should route to it and ≥2 close-sounding ones that shouldn't.
3. Run:
   ```sh
   python3 -m unittest discover -s tests
   python3 scripts/package.py
   python3 scripts/validate.py
   python3 evals/routing/run.py --verbose
   ```
4. Update CHANGELOG.md.

## Licence
By contributing you agree that your contribution is licensed under the MIT licence. Write original prose; credit ideas from other projects in the skill's `## Credits`.
