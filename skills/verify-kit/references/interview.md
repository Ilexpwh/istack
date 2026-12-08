# Interviewing the repository

Answer each question from what is in the repository and from what happens when you run it. Note the file or the command behind every answer; the answers go into the kit's README, not into a file of their own. Ask the user only for what cannot be observed: an account, a licence, a device.

## Surface
- What does a user touch? A web UI, a CLI or TUI, a desktop app, an HTTP API, a mobile app.
- With several, which is the main one? List the others in the reply; they can get journeys later. A command that only starts the product is how it runs, not a surface.
- Is there a user surface at all? A library is used through its tests and its examples. It needs no kit.

## Run
- Which command starts it locally? Prefer the one the repository documents: a package script, a `Makefile` target, the quick start in its README, the job CI uses.
- What does it need: ports, environment variables, a database, seed data, a sign-in?
- Does it reach a usable state from an empty data folder? Migrations and seed data belong to Launch.
- How do you know it is ready? A log line or a prompt, not a pause. A health check can pass while start-up scripts still run.
- A short-lived CLI has no server to keep alive: Launch builds it once, and each drive starts its own session.

## Drive
- What already drives it? Look first: e2e or smoke folders, Playwright or Cypress config, `expect` scripts, request collections, a debug port.
- If nothing does, which driver fits: a browser over the DevTools protocol for web and Electron, a `tmux` or pty session for a CLI or TUI, plain HTTP for a service. A terminal or a browser driver is built with `../../build-harness/SKILL.md`; a few lines around an HTTP client need no skill.
- Which handles are stable? Roles, labels, `data-*` attributes, prompt strings and routes, not coordinates or tab order.

## Observe
- What can be captured as proof: screenshots, terminal transcripts, response bodies, logs, exit codes, rows in a store?
- Which side effects does each action leave, and where can they be read?
- If the safe path is a dry-run or a test mode, what does it really skip? Watch it (files, network, git refs) instead of trusting its name.

## Isolate
- Where does a drive keep its scratch state: the data folder, a process id, a log? In a folder the kit ignores, such as `.verify/run/`, which Cleanup removes.
- Can two instances run side by side, with their own ports, data folders and profiles? If not, write `instances: one`: reviewers and workers then never launch their own, and drives run one at a time.
- Which test account may a drive use, and under which variable names do its credentials arrive? The kit names the variables, never the values.

## A broken base
If the checkout does not build or start, stop the interview. Fix it, or report the exact failure and reply `blocked`. When only an unrelated asset is missing (a folder the product never serves, a sample config), Launch may create it, marked as scaffolding for verification, and Cleanup removes it.
