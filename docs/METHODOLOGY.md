# Methodology

## Time to interactive (TTI)

*TTI is the time from asking for a sandbox to getting a result from it.*

1. Start the timer.
2. Create the sandbox and wait until the platform reports it ready.
3. Run the first command (default `node -v`; set `BENCH_FIRST_COMMAND`).
4. Stop the timer.
5. Clean up. **Cleanup is not timed.**

Timeouts: create 120 s, first command 30 s, cleanup 15 s (configurable in `tti_bench/config.py`).
An iteration that does not finish inside its timeout counts as a failure, not as a slow success.

## Run shapes

- **Sequential**: one at a time; shows the steady-state per-sandbox latency.
- **Burst**: N creations launched concurrently with no stagger. Sizes escalate 10, 25, 100 and only continue while the previous burst
  achieved 100% success. A platform that cannot serve 25 should not be hammered with 100.

## Statistics

Median, mean, p95, p99, min, max, success rate, wall-clock for the whole burst, and an optional trimmed view (drop the slowest N%).
Report the untrimmed numbers by default.

## Composite score (example)

Weighted log-scale scores of median, p95 and p99, multiplied by the success rate. The weights and the best/worst anchors are
parameters, not a standard; use the composite only to compare runs made with identical settings.

## Honest claims

- **State the concurrency.** "Median 1.5 s at 10 concurrent" is not "median 1.5 s at 100 concurrent".
- **State cold or warm**, the region, the size and the template.
- **Compare like with like.** A competitor's published number at a different concurrency or a different first command is not comparable.
- A marketing target that the measured p95 does not support should be left out of the deck.

## Latency breakdown

For each API call: DNS, TCP connect, TLS, server time (to first byte) and total, via curl write-out timings with a keep-alive series.
For the lifecycle: API acknowledgement, acknowledgement-to-ready (the platform's provisioning time), first command, and delete. This tells you
whether a slow TTI is the network, the API, or the provisioning path.

## Safety

- Only sandboxes created by the run are deleted (recorded ids), even if the process is interrupted.
- The credential is read from the environment, never printed, and passed to curl through its stdin config so it is not visible in the process list.
- Names carry a prefix and a per-run tag so any stray resource is recognisable by a human.
- Benchmarks create billable resources: start with a small sequential run and a low `BENCH_TTL_SECONDS`.
