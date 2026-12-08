#!/usr/bin/env python3
"""Draw the README's images as SVG files, one light and one dark variant each, into docs/assets/.

GitHub strips CSS and inline SVG from a README, so the visuals ship as images. An image can't load web
fonts, so the text uses system fonts, and every text run is checked against a width estimate that errs
wide (DejaVu and Segoe UI Bold run wider than San Francisco). Rerun after changing a number an image shows:

    python3 scripts/readme_images.py           # write docs/assets/*.svg
    python3 scripts/readme_images.py --check   # fail if a file is out of date
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "assets"

THEMES = {
    "light": dict(paper="#F3F5FA", card="#FFFFFF", ink="#161E35", muted="#586177", rule="#DCE2EC", accent="#2B4FC6",
                  soft="#E5EBFB", bar="#2B4FC6", bar_rest="#7F889C", shadow="#161E35", shadow_alpha="0.16",
                  todo="#7F889C", doing="#2869DA", pr="#7646D0", merged="#4656D2", released="#0C8586",
                  verified="#18925A", blocked="#B87308"),
    "dark": dict(paper="#0D1221", card="#151C30", ink="#E7EBF4", muted="#9AA4BA", rule="#27304F", accent="#8FA9FF",
                 soft="#1D2850", bar="#6A88EC", bar_rest="#566188", shadow="#000000", shadow_alpha="0.5",
                 todo="#929BB0", doing="#6EA1FF", pr="#B08CFF", merged="#8E9AFF", released="#43C4C4",
                 verified="#4FCB8D", blocked="#E5A63E"),
}
STATE = {"todo": "todo", "doing": "doing", "pr-open": "pr", "merged": "merged", "released": "released",
         "verified": "verified", "VERIFIED": "verified", "blocked": "blocked", "dropped": "todo"}
FONTS = {
    "display": "'Avenir Next','Segoe UI',system-ui,-apple-system,'Helvetica Neue',Arial,sans-serif",
    "body": "system-ui,-apple-system,'Segoe UI','Helvetica Neue',Arial,sans-serif",
    "mono": "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace",
}
# Average advance per character as a fraction of the font size, erring wide.
ADVANCE = {"display": 0.6, "body": 0.55, "bold": 0.6, "mono": 0.61}
problems = []


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def est(s, size, kind, weight=None, ls=0.0):
    key = "bold" if kind == "body" and (weight or 400) >= 600 else kind
    return len(s) * (size * ADVANCE[key] + ls)


def wrap(s, size, kind, width):
    lines, cur = [], ""
    for word in s.split():
        cand = f"{cur} {word}".strip()
        if cur and est(cand, size, kind) > width:
            lines.append(cur)
            cur = word
        else:
            cur = cand
    return lines + [cur]


class Svg:
    def __init__(self, name, w, h, t, label):
        self.name, self.w, self.h, self.t, self.label, self.parts = name, w, h, t, label, []

    def add(self, s):
        self.parts.append(s)

    def check(self, s, width, maxw):
        if maxw is not None and width > maxw:
            problems.append(f"{self.name}: '{s}' may need {width:.0f}px, has {maxw:.0f}px")

    def text(self, x, y, s, size, kind="body", color="ink", weight=None, anchor="start", ls=0.0, maxw=None):
        self.check(s, est(s, size, kind, weight, ls), maxw)
        attrs = f'x="{x:.1f}" y="{y:.1f}" class="{kind[0]}" font-size="{size}" fill="{self.t[color]}"'
        if weight:
            attrs += f' font-weight="{weight}"'
        if anchor != "start":
            attrs += f' text-anchor="{anchor}"'
        if ls:
            attrs += f' letter-spacing="{ls}"'
        self.add(f"<text {attrs}>{esc(s)}</text>")

    def runs(self, x, y, runs, anchor="start", maxw=None):
        """One line of mixed styles: (text, size, kind, color, weight). Returns the estimated width."""
        spans, width = [], 0.0
        for s, size, kind, color, weight in runs:
            width += est(s, size, kind, weight)
            w = f' font-weight="{weight}"' if weight else ""
            spans.append(f'<tspan class="{kind[0]}" font-size="{size}" fill="{self.t[color]}"{w}>{esc(s)}</tspan>')
        self.check("".join(r[0] for r in runs), width, maxw)
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" xml:space="preserve"{a}>{"".join(spans)}</text>')
        return width

    def rect(self, x, y, w, h, fill="card", stroke=None, rx=0, extra=""):
        s = f' stroke="{self.t[stroke]}"' if stroke else ""
        f = self.t[fill] if fill in self.t else fill
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{f}"{s}{extra}/>')

    def line(self, x1, y1, x2, y2, color="rule", width=1):
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{self.t[color]}" '
                 f'stroke-width="{width}"/>')

    def card(self, x, y, w, h):
        self.rect(x, y, w, h, "card", "rule", 12, ' filter="url(#shadow)"')

    def pill(self, x, cy, label, size=12.5):
        """A tracker state chip; returns its width."""
        color = self.t[STATE[label]]
        h = round(size * 1.85)
        w = 24 + est(label, size, "mono") + 11
        self.add(f'<rect x="{x:.1f}" y="{cy - h / 2:.1f}" width="{w:.1f}" height="{h}" rx="{h / 2}" fill="{color}" '
                 f'fill-opacity="0.13" stroke="{color}" stroke-opacity="0.4"/>')
        self.add(f'<circle cx="{x + 12.5:.1f}" cy="{cy:.1f}" r="3.6" fill="{color}"/>')
        self.add(f'<text x="{x + 22:.1f}" y="{cy + size * 0.36:.1f}" class="m" font-size="{size}" font-weight="500" '
                 f'fill="{color}">{esc(label)}</text>')
        return w

    def stamp(self, cx, cy, label="VERIFIED", size=12):
        w = est(label, size, "mono", ls=1.5) + 16
        c = self.t["verified"]
        self.add(f'<g transform="rotate(-6 {cx:.1f} {cy:.1f})"><rect x="{cx - w / 2:.1f}" y="{cy - 12:.1f}" '
                 f'width="{w:.1f}" height="24" rx="4" fill="none" stroke="{c}" stroke-width="2"/>'
                 f'<text x="{cx:.1f}" y="{cy + 4.3:.1f}" class="m" font-size="{size}" font-weight="700" '
                 f'letter-spacing="1.5" text-anchor="middle" fill="{c}">{label}</text></g>')

    def render(self):
        t = self.t
        style = "".join(f".{k[0]}{{font-family:{v}}}" for k, v in FONTS.items())
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{esc(self.label)}">\n'
                f"<title>{esc(self.label)}</title>\n"
                f"<style>{style}text{{font-kerning:normal}}</style>\n"
                f'<defs><filter id="shadow" x="-10%" y="-10%" width="120%" height="140%">'
                f'<feDropShadow dx="0" dy="8" stdDeviation="10" flood-color="{t["shadow"]}" '
                f'flood-opacity="{t["shadow_alpha"]}"/></filter></defs>\n'
                f'<rect width="{self.w}" height="{self.h}" rx="16" fill="{t["paper"]}"/>\n'
                + "\n".join(self.parts) + "\n</svg>\n")


def hero(t):
    s = Svg("hero", 960, 384, t, "istack. Delegate outcomes. Trust the ledger. Done means seen working.")
    x = 44
    s.text(x, 70, "OPEN-SOURCE SKILL PACK · CLAUDE CODE & CODEX · MIT", 11.5, "mono", "muted", ls=1.2, maxw=450)
    s.text(x - 4, 158, "istack", 92, "display", "ink", weight=800, ls=-3, maxw=450)
    for i, (line, color) in enumerate([("Delegate outcomes.", "ink"), ("Trust the ledger.", "ink"),
                                       ("Done means seen working.", "verified")]):
        s.text(x, 210 + i * 35, line, 27, "display", color, weight=600, maxw=450)
    facts = []
    for n, label in [("34", "skills"), ("13", "playbooks"), ("12", "principles"), ("2", "hooks")]:
        facts += [(n, 13.5, "mono", "ink", 700), (f" {label}   ", 13.5, "mono", "muted", None)]
    s.runs(x, 334, facts, maxw=450)

    cx, cy, cw, ch = 520, 40, 396, 304
    s.card(cx, cy, cw, ch)
    s.text(cx + 16, cy + 23, "rate-limit / run/TRACKER.md", 11.5, "mono", "muted", maxw=260)
    s.text(cx + cw - 16, cy + 23, "W1", 11.5, "mono", "muted", anchor="end")
    s.line(cx, cy + 36, cx + cw, cy + 36)
    s.text(cx + 16, cy + 68, "Limiter middleware", 18, "display", "ink", weight=600, maxw=240)
    s.text(cx + 16, cy + 90, "Each state recorded as it happened", 13, "body", "muted", maxw=260)
    s.stamp(cx + cw - 62, cy + 66)
    rows = [("21:04", "todo", "from the charter"), ("21:10", "doing", "worker W1-api"), ("22:31", "pr-open", "PR #31"),
            ("23:02", "merged", "CI green, reviewed"), ("23:40", "released", "on staging"),
            ("23:52", "verified", "evidence attached")]
    y0, pitch, dot_x = cy + 126, 31, cx + 26
    s.line(dot_x, y0 - 4, dot_x, y0 - 4 + pitch * (len(rows) - 1), "rule", 2)
    for i, (time, state, note) in enumerate(rows):
        y = y0 + i * pitch
        s.add(f'<circle cx="{dot_x}" cy="{y - 4}" r="5" fill="{t[STATE[state]]}" stroke="{t["card"]}" stroke-width="2"/>')
        s.text(cx + 42, y, time, 12, "mono", "muted")
        s.pill(cx + 92, y - 4, state, 12)
        s.text(cx + 200, y, note, 13, "body", "muted", maxw=cw - 200 - 12)
    return s


def summary(t):
    s = Svg("summary", 960, 556, t, "Example run summary: Question, Answer, Evidence; tracker W1 verified, W2 merged, "
            "W3 doing; waiting on you: B1, sign in to the staging deploy CLI")
    x, y, w = 24, 24, 912
    s.card(x, y, w, 508)
    s.text(x + 20, y + 25, ".context-ledger/tasks/rate-limit/run/SUMMARY.md", 12.5, "mono", "muted", maxw=600)
    s.text(x + w - 20, y + 25, "09:02", 12.5, "mono", "muted", anchor="end")
    s.line(x, y + 40, x + w, y + 40)
    s.text(x + 20, y + 76, "Summary: rate limiting for the todo API", 20, "display", "ink", weight=600, maxw=860)
    c1, c2, c3 = x + 20, x + 226, x + 692

    def header(yy, names):
        for cx, name in zip((c1, c2 if len(names[1]) > 2 else c1 + 52, c3), names):
            s.text(cx, yy, name, 11, "mono", "muted", ls=1.2)

    header(y + 112, ("QUESTION", "ANSWER", "EVIDENCE"))
    qa = [("Is it done?", "1 of 3 verified; 1 merged, 1 doing", "TRACKER.md"),
          ("What needs me?", "1 item: B1", "BLOCKED.md"),
          ("What was decided?", "Token bucket per API key", "DECISIONS.md")]
    for i, (q, a, e) in enumerate(qa):
        yy = y + 124 + i * 38
        s.line(x + 20, yy, x + w - 20, yy)
        s.text(c1, yy + 25, q, 15, "body", "ink", maxw=c2 - c1 - 12)
        s.text(c2, yy + 25, a, 15, "body", "ink", maxw=c3 - c2 - 12)
        s.text(c3, yy + 25, e, 13, "mono", "muted", maxw=x + w - 20 - c3)
    s.text(c1, y + 264, "ID", 11, "mono", "muted", ls=1.2)
    s.text(c1 + 52, y + 264, "CHANGE", 11, "mono", "muted", ls=1.2)
    s.text(c3, y + 264, "STATE", 11, "mono", "muted", ls=1.2)
    items = [("W1", "Limiter middleware", "verified"), ("W2", "Per-key limits in gateway config", "merged"),
             ("W3", "Docs: limits and Retry-After", "doing")]
    for i, (iid, change, state) in enumerate(items):
        yy = y + 276 + i * 42
        s.line(x + 20, yy, x + w - 20, yy)
        s.text(c1, yy + 27, iid, 13.5, "mono", "ink", weight=600)
        s.text(c1 + 52, yy + 27, change, 15, "body", "ink", maxw=c3 - c1 - 64)
        if state == "verified":
            s.stamp(c1 + 52 + est(change, 15, "body") + 56, yy + 21)
        s.pill(c3, yy + 22, state, 12.5)
    by = y + 414
    s.rect(x + 20, by, w - 40, 74, "none", "blocked", 8, ' stroke-dasharray="5 4" stroke-width="1.5"')
    s.text(x + 38, by + 25, "WAITING ON YOU", 11, "mono", "blocked", ls=1.2)
    s.runs(x + 38, by + 54, [("B1", 13.5, "mono", "ink", 700),
                             ("  Sign in to the staging deploy CLI: run ", 15, "body", "ink", None),
                             ("deployctl login --env staging", 13.5, "mono", "ink", None),
                             ("  (unblocks W2)", 15, "body", "muted", None)], maxw=w - 76)
    return s


WHY = [("Homework handed back", "“Here are the steps to deploy,” when the agent had a shell and the access.",
        "no-homework", "Do it. Hand over only what needs a human, as one exact command."),
       ("Done without evidence", "“Tests pass” or “merged”, while the running service still misbehaves.",
        "prove-it-live", "One verdict per claim, checked on the real target, with an evidence file."),
       ("Lost context", "Days, compactions and machine switches erase what was decided and why.",
        "ledger", "Goal, tracker, decisions and evidence on disk, restored by hooks."),
       ("Silent parallel failure", "Workers stall, or a rate limit quietly swaps in a weaker model.",
        "fan-out", "Named, timeboxed workers that report status; stuck ones get taken over."),
       ("Re-taught environment", "The same accounts, network quirks and tool versions, explained every session.",
        "istack-setup", "A private profile the agent reads at the start of every run."),
       ("Secrets in prompts", "A password pasted once, kept in plain-text history for good.",
        "guard hook", "Stops a secret-shaped prompt before it reaches the model.")]


def why(t):
    pad, cols, inner = 22, 3, 24
    cw = (912 - 2) / cols
    tw = cw - 2 * pad
    wrapped = [(title, wrap(seen, 14.5, "body", tw), name, wrap(fix, 14.5, "body", tw)) for title, seen, name, fix in WHY]
    seen_lines = max(len(w[1]) for w in wrapped)
    fix_lines = max(len(w[3]) for w in wrapped)
    ch = 44 + seen_lines * 21 + 22 + 30 + fix_lines * 21 + 16
    h = inner * 2 + ch * 2 + 1
    s = Svg("why", 960, int(h), t, "Six ways delegated work fails, and the istack piece that closes each gap: "
            + "; ".join(f"{a}: {c}" for a, _, c, _ in WHY))
    s.rect(inner, inner, 912, ch * 2 + 1, "rule", None, 12)
    for i, (title, seen, name, fix) in enumerate(wrapped):
        col, row = i % cols, i // cols
        x, y = inner + col * (cw + 1), inner + row * (ch + 1)
        rx = 12 if False else 0
        s.rect(x, y, cw, ch, "card", None, rx)
        s.text(x + pad, y + 38, title, 18, "display", "ink", weight=600, maxw=tw)
        for j, line in enumerate(seen):
            s.text(x + pad, y + 64 + j * 21, line, 14.5, "body", "muted", maxw=tw)
        ry = y + 44 + seen_lines * 21 + 10
        s.line(x + pad, ry, x + cw - pad, ry)
        s.text(x + pad, ry + 26, name, 13, "mono", "verified", weight=700, maxw=tw)
        for j, line in enumerate(fix):
            s.text(x + pad, ry + 50 + j * 21, line, 14.5, "body", "ink", maxw=tw)
    # Round the grid's outer corners by masking with the paper colour.
    s.add(f'<rect x="{inner - 6}" y="{inner - 6}" width="{912 + 12}" height="{ch * 2 + 13}" rx="18" fill="none" '
          f'stroke="{t["paper"]}" stroke-width="12"/>')
    s.add(f'<rect x="{inner}" y="{inner}" width="912" height="{ch * 2 + 1}" rx="12" fill="none" stroke="{t["rule"]}"/>')
    return s


FLOW = [("Intake", ["intake,", "research"]), ("Charter", ["charter,", "grill"]),
        ("Design", ["architect,", "frontend-ui"]), ("Plan", ["plan-slices"]), ("Build", ["fan-out, tdd,", "diagnose"]),
        ("Verify", ["build-harness"]), ("Review", ["review-change,", "security-check"]),
        ("Land", ["land,", "deploy-safely"]), ("Prove live", ["prove-it-live"]), ("Report", ["report,", "draft-message"]),
        ("Learn", ["retro"])]


def flow(t):
    cw, gap, chh, top = 132, 24, 100, 24
    s = Svg("flow", 960, top * 4 + chh * 2 + 52 + 4, t, "How a run goes: " + ", ".join(p for p, _ in FLOW)
            + ". The ledger records goal, tracker, decisions, blockers and evidence at every step.")
    row2_x = 24 + (912 - (5 * cw + 4 * gap)) / 2
    pos = [(24 + i * (cw + gap), top) for i in range(6)] + [(row2_x + i * (cw + gap), top * 2 + chh) for i in range(5)]
    for i, ((phase, skills), (x, y)) in enumerate(zip(FLOW, pos)):
        s.rect(x, y, cw, chh, "card", "rule", 10)
        s.text(x + 14, y + 24, f"{i + 1:02d}", 11, "mono", "muted")
        s.text(x + 14, y + 50, phase, 17, "display", "ink", weight=600, maxw=cw - 24)
        for j, skill in enumerate(skills):
            s.text(x + 14, y + 72 + j * 17, skill, 11.5, "mono", "muted", maxw=cw - 20)
        nxt = pos[i + 1] if i + 1 < len(pos) else None
        if nxt and nxt[1] == y:
            ax, ay = x + cw + 6, y + chh / 2
            s.line(ax, ay, ax + gap - 14, ay, "muted", 1.5)
            s.add(f'<path d="M{ax + gap - 14:.1f},{ay - 4} l6,4 l-6,4 z" fill="{t["muted"]}"/>')
    # Row 1's end runs down and back to row 2's start.
    x6, y6 = pos[5][0] + cw / 2, top + chh
    x7, y7 = pos[6][0] + cw / 2, top * 2 + chh
    mid = (y6 + y7) / 2
    s.add(f'<path d="M{x6:.1f},{y6 + 2} V{mid - 6} q0,6 -6,6 H{x7 + 6:.1f} q-6,0 -6,6 V{y7 - 8}" fill="none" '
          f'stroke="{t["muted"]}" stroke-width="1.5"/>')
    s.add(f'<path d="M{x7 - 4:.1f},{y7 - 8} l4,6 l4,-6 z" fill="{t["muted"]}"/>')
    by = top * 3 + chh * 2
    s.rect(24, by, 912, 52, "soft", None, 10)
    s.runs(44, by + 32, [("ledger", 13.5, "mono", "accent", 700),
                         ("   Goal, tracker, decisions, blockers and evidence: written at every step, restored after "
                          "compaction.", 14.5, "body", "ink", None)], maxw=872)
    return s


def ledger(t):
    s = Svg("ledger", 960, 400, t, "Tracker states: todo, doing, pr-open, merged, released, verified; blocked or "
            "dropped from any state with a reason. Gates: pr-open needs a PR, verified needs evidence, complete "
            "means complete. Example evidence file with a VERIFIED verdict.")
    states = ["todo", "doing", "pr-open", "merged", "released", "verified"]
    widths = [24 + est(st, 14, "mono") + 11 for st in states]
    arrow = 34
    total = sum(widths) + arrow * (len(states) - 1)
    x = 24 + (912 - total) / 2
    for i, st in enumerate(states):
        s.pill(x, 50, st, 14)
        x += widths[i]
        if i < len(states) - 1:
            s.text(x + arrow / 2, 56, "→", 17, "body", "muted", anchor="middle")
            x += arrow
    side = [("From any state:", "text"), ("blocked", "pill"), ("dropped", "pill"),
            ("each needs a reason, and so does moving backwards.", "text")]
    ws = [est(v, 14.5, "body") * 0.9 if k == "text" else 24 + est(v, 12.5, "mono") + 11 for v, k in side]
    x = 24 + (912 - (sum(ws) + 12 * 3)) / 2
    for (v, k), w in zip(side, ws):
        if k == "text":
            s.text(x, 107, v, 14.5, "body", "muted")
        else:
            s.pill(x, 102, v, 12.5)
        x += w + 12
    gates = [("pr-open needs a PR", "No pull-request state without its link."),
             ("verified needs evidence", "A record whose Verdict reads VERIFIED."),
             ("Complete means complete", "No closing while an item or blocker is open.")]
    for i, (title, desc) in enumerate(gates):
        y = 156 + i * 72
        s.rect(24, y, 3, 54, "verified")
        s.text(42, y + 20, title, 16, "body", "ink", weight=600, maxw=350)
        s.text(42, y + 44, desc, 14, "body", "muted", maxw=350)
    cx, cy, cw = 424, 148, 512
    s.card(cx, cy, cw, 228)
    s.text(cx + 18, cy + 24, "run/evidence/w1-staging.md", 12, "mono", "muted")
    s.line(cx, cy + 38, cx + cw, cy + 38)
    rows = [("CLAIM", "Over 100 requests in 10 s on one key get 429"),
            ("TARGET", "staging api, serving the merge commit's image"),
            ("BASELINE", "Before release: 200 of 200 returned 200"),
            ("TREATMENT", "After release: 100 got 200, 100 got 429"), ("VERDICT", None)]
    for i, (k, v) in enumerate(rows):
        y = cy + 38 + i * 38
        if i:
            s.line(cx + 18, y, cx + cw - 18, y)
        s.text(cx + 18, y + 24, k, 11, "mono", "muted", ls=1)
        if v:
            s.text(cx + 124, y + 24, v, 14.5, "body", "ink", maxw=cw - 124 - 16)
        else:
            s.pill(cx + 124, y + 19, "VERIFIED", 12.5)
    return s


TILES = [("361", "tests pass: ledger and its hooks, workspace map, kit checker, guard, installer, miner, document checkers"),
         ("144/144", "prompts reach their skill; 88/88 near-misses don't"),
         ("7/7", "checks in a live Claude Code run that fixed a planted bug"),
         ("34/34", "skills pass SkillEvaluator's Tier 1 gate in CI")]


def scorecard(t):
    gap = 20
    tw = (912 - gap * (len(TILES) - 1)) / len(TILES)
    wrapped = [(v, wrap(d, 13.5, "body", tw - 4)) for v, d in TILES]
    lines = max(len(w) for _, w in wrapped)
    h = 24 + 3 + 48 + 18 + lines * 19 + 22
    s = Svg("scorecard", 960, h, t, "Checked, not claimed: " + "; ".join(f"{v} {d}" for v, d in TILES))
    for i, (value, desc) in enumerate(wrapped):
        x = 24 + i * (tw + gap)
        s.rect(x, 24, tw, 3, "verified")
        s.text(x, 74, value, 32, "display", "ink", weight=800, maxw=tw)
        for j, line in enumerate(desc):
            s.text(x, 100 + j * 19, line, 13.5, "body", "muted", maxw=tw)
    return s


PACKS = [("Cursor Team Kit", 18, 18), ("istack", 25, 30), ("pstack", 48, 59), ("superpowers", 8, 15),
         ("addyosmani/agent-skills", 13, 26), ("mattpocock/skills", 7, 27), ("gstack", 0, 61)]


def chart(t):
    pitch, bar_h, top = 38, 20, 108
    bottom = top + pitch * len(PACKS)
    s = Svg("tier1-packs", 960, bottom + 74, t, "Share of skills passing every blocking SkillEvaluator Tier 1 check, "
            "as each pack ships: " + "; ".join(f"{n} {round(100 * p / k)}% ({p} of {k})" for n, p, k in PACKS))
    s.text(24, 44, "Skills passing every blocking Tier 1 check, as each pack ships", 19, "display", "ink", weight=600,
           maxw=912)
    s.text(24, 70, "NVIDIA SkillEvaluator 1.4.0, static checks, no LLM and no baselines; 236 skills in 7 packs", 13.5,
           "body", "muted", maxw=912)
    x0, full = 230, 560
    for pct in (0, 25, 50, 75, 100):
        gx = x0 + full * pct / 100
        s.line(gx, top - 10, gx, bottom - 8, "rule", 1)
        s.text(gx, bottom + 10, f"{pct}%", 11, "mono", "muted", anchor="middle")
    for i, (name, passed, total) in enumerate(PACKS):
        y = top + i * pitch
        me = name == "istack"
        s.text(x0 - 14, y + 15, name, 14.5, "body", "ink", weight=700 if me else None, anchor="end", maxw=x0 - 38)
        w = full * passed / total
        if w >= 4:
            s.add(f'<path d="M{x0},{y} h{w - 4:.1f} a4,4 0 0 1 4,4 v{bar_h - 8} a4,4 0 0 1 -4,4 h-{w - 4:.1f} z" '
                  f'fill="{t["bar"] if me else t["bar_rest"]}"/>')
        label = f"{round(100 * passed / total)}% · {passed} of {total}"
        s.text(x0 + w + 10, y + 15, label, 13.5, "body", "ink" if me else "muted", weight=700 if me else None,
               maxw=936 - (x0 + w + 10))
    s.text(24, bottom + 50, "istack's CI now gates all 34 skills, with reviewed baselines for known false positives. "
           "Details: docs/skillevaluator.", 13, "body", "muted", maxw=912)
    return s


def outputs():
    files = {}
    for theme, t in THEMES.items():
        for make in (hero, summary, why, flow, ledger, scorecard, chart):
            svg = make(t)
            files[OUT / f"{svg.name}-{theme}.svg"] = svg.render()
    return files


def main(argv):
    files = outputs()
    if problems:
        print("Text may overflow:", *sorted(set(problems)), sep="\n  ", file=sys.stderr)
        return 1
    if "--check" in argv:
        stale = [p for p, text in files.items() if not p.is_file() or p.read_text(encoding="utf-8") != text]
        for p in stale:
            print(f"out of date: {p.relative_to(ROOT)}", file=sys.stderr)
        return 1 if stale else 0
    OUT.mkdir(parents=True, exist_ok=True)
    for path, text in files.items():
        path.write_text(text, encoding="utf-8")
    print(f"Wrote {len(files)} images to {OUT.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
