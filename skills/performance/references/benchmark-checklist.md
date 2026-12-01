# Benchmark checklist

Answer every question with a run, not by reading code. A question you can't answer makes the verdict inconclusive, and the report names the gap.

## Before the first run
- Write the sentence you expect to ship, with its numbers: "p95 of `GET /search` 410 ms → 280 ms on staging at 50 rps, 7 runs per side".
- Read the script. Note what is inside the timed region, what is outside it, and how failures are counted. If failures aren't counted, add a count.
- Check the machine: load average (`uptime`), core count (`nproc` on Linux, `sysctl -n hw.ncpu` on macOS), and other heavy processes. If you can't make it quiet, alternate the two sides so both see the same noise, and say so.

## Setup
- **One machine, one session.** Baseline and treatment run on the same host, build mode (release, production flags), dataset, config and versions.
- **Warm-up.** Discard the first runs (JIT, caches, connection pools, lazy start-up) unless the claim is about a cold start. Measure cold start on purpose and label it.
- **Repeats.** At least five runs per side, alternating A, B, A, B, so drift and warm caches favour neither.
- **Fixed budget per run.** The same request count, duration or sample count on both sides.
- **The load generator.** Check its own CPU and connection limits. If it saturates first, you measured the load generator.

## Questions
1. **Why not twice as fast?** Name what bounds the number: a hot function, a lock, I/O wait, a query, the network, the load generator. Take the profile in a run you don't report.
2. **Was each side tuned?** Release build, production-like pools, caches, indexes and batch sizes. A side left on defaults compares settings, not code.
3. **Is it possible?** Compare bytes per second with disk and network bandwidth, and operations per second with available cores. Removing a piece that takes 10% of the time can make the whole at most about 11% faster. A result past a limit measured something else.
4. **Did anything fail?** Count non-success responses, timeouts, retries and wrong outputs. Fast failures look like speed.
5. **Is the delta larger than the spread?** Report the median and the range per side. A gap inside the range is no measurable difference.
6. **Does it matter end to end?** Put a micro result next to the user-facing path it belongs to, and report its share of that path.
7. **Did the work happen?** Confirm the request reached the server, the rows were written, the bytes were read and the result was used. Unawaited promises, uniterated generators and discarded results time nothing.

## Report
- Lead with the verdict: faster, slower, no measurable difference, or inconclusive.
- Give the number with its unit, the run count, the range and the limiter: "p95 410 → 280 ms, 7 runs per side, range 270–295 ms after, bound by one query per row".
- Call it inconclusive when the limiter is unknown, a side was untuned, or questions 4 or 7 weren't checked.
- Put the raw runs in the evidence file; keep one headline number in the PR body.

Adapted from pstack's `benchmark-checklist` by Lauren Tan; the prose here is original.
