# Playbook: review-a-pr

Someone else's PR or diff needs a review, an explanation, or both.
**Default tier:** T0 for the code; posting the review is T2.

1. **Show the work.** Run `show-the-work`: what the change does, why, and a diagram if it spans components.
2. **Review.** Run `review-change` with a fresh reviewer. Add `security-check` when the diff touches a trust boundary.
3. **Draft the review and the reply** as files with `draft-message`: the PR review comments, and a short message to the author in their language.
4. **Post** when the tier allows it; otherwise hand over the two files.

**Exit:** the explanation, run-proven findings and drafted (or posted) review exist.
