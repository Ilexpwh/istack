# A judge on another model

**Decided:** 2026-12-08. **Reason:** The draft for the verification-kit release let the profile name a second model, and had `review-change` and the milestone close start the reviewer or the verifier on it. It was cut in the design review.

**No observed failure.** The register has runs where the builder judged its own work, and the answer to those is already in the pack: a verdict counts only from an agent that did not write the code, working from the contract and the target alone (`check-the-claim`, the `verifier` subagent). No row records a fresh agent on the same model passing work that a different model would have failed.

**A model that changes without being asked for was rejected before.** A session that changes model part-way surprises the person paying for it and makes two runs hard to compare. The pack leaves the choice of model to the host and the user.

**What would reopen this.** Runs in which a fresh verifier on the same model passed something that was then shown broken on the target, more than once, with the evidence files to compare.
