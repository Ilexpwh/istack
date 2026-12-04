# Playbook: explore

Build several real versions of an idea, cut most of them cheaply, and decide the rest by a date and a threshold agreed before anyone sees results. For "which onboarding works better?"; a known change to ship is `feature`.
**Default tier:** T1 for prototypes in sandboxes or behind a flag; T2 to show a survivor on staging. Anything real users see in production is T3: staged with the exact command, never started without you.

1. **Charter the experiment.** Run `charter` with keep-or-kill criteria, not a fixed design: who it is for, the metric, the threshold, the observation window, the decide-by date and the default when the date passes (kill). Name who decides and who maintains a keeper.
2. **Checks first.** Build the dogfood check once with `build-harness` (a scripted flow, a probe, a metric query) so every variant is judged the same way.
3. **Plan the variants** with `plan-slices`: one slice per variant (`W1-a`, `W1-b`, ...), all in one wave, each with `track --due <decide-by date>`. Shared code is a `W0` slice.
4. **Build them in parallel** with `fan-out`, one worker per variant. Real code with a working UI or API, not wireframes.
5. **Dogfood and cut.** Run the check on every variant with `prove-it-live`. Drop each one that misses the bar with `track --state dropped --note '<metric> <value> vs <threshold>'`; one the model could not build gets `--note 'impossible (<model>): <why>'`. Record the cut with `decide`.
6. **Expose the survivors safely.** Put the remaining one to three behind a flag or in a small cohort with `deploy-safely`, within the tier.
7. **Decide on the date.** By the due date, check the keep threshold with `prove-it-live`. `VERIFIED` keeps it: hand it to the `feature` playbook to land properly. Otherwise drop it and `cleanup` its flag, branch and data. A later date is a goal revision with a reason, never a silent extension.
8. **Report the learning** with `report`, every variant's verdict included; write a `techreport` page when others need the reasoning.

**Exit:** every variant is kept or dropped by its date with a verdict and evidence, and `ledger metrics` shows nothing overdue.
