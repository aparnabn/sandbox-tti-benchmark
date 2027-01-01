# What broke and how I fixed it: sandbox-tti-benchmark

This file records real failures and risks found while building, deploying and hardening this project, and how each one is now guarded. The project was built through outcome-directed agentic engineering: AI agents wrote much of the code, and I set the specs, test harnesses and acceptance gates and verified the results. Evidence for this repo is thin. Entries are design guards backed by tests and code.

Entries marked **Guarded against** describe a failure mode the code and tests are built to stop. They are not claims that an incident happened.

## 1. Guarded against: the API key showing up in the process list

- **What broke / risk:** Passing a bearer token to `curl` on the command line exposes it to anyone who can run `ps` on the machine.
- **How it showed up:** Design guard. No incident is claimed.
- **Root cause:** Command-line arguments are visible to other users on the same host.
- **Fix:** The latency tool hands curl its config, including the credential, through stdin (`curl -K -`).
- **How we verify it stays fixed:** Code review point in `tti_bench/latency.py`. The redactor also scrubs printed summaries.
- **Evidence:** `tti_bench/latency.py`.

## 2. Guarded against: escalating load on a failing system

- **What broke / risk:** Raising concurrency after failures produces meaningless startup numbers and wastes billable resources.
- **How it showed up:** Design guard. No incident is claimed.
- **Root cause:** Fixed burst schedules that ignore the error rate.
- **Fix:** Bursts step from 10 to 25 to 100, and only move up after 100% success at the previous size. Statistics are trimmed so one outlier cannot dominate.
- **How we verify it stays fixed:** `tests/test_bench.py::test_burst_against_mock` and `test_stats_trim`.
- **Evidence:** `tti_bench/bench.py`; `tests/test_bench.py`.

## Lessons that changed how I build

- **A startup number without conditions is marketing.** State concurrency, what "ready" means and the success rate alongside every figure.
- **Treat secrets in process arguments as a leak.**
