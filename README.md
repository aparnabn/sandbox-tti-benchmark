# Sandbox time-to-interactive benchmark

[![CI](https://github.com/aparnabn/sandbox-tti-benchmark/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/aparnabn/sandbox-tti-benchmark/actions/workflows/ci.yml)

Honest, reproducible benchmarks for code-execution sandbox platforms: **time to interactive** (create, wait until ready, run a first command) in sequential and escalating burst shapes, plus a **latency breakdown** that separates network, API and provisioning time.

> **How this was built:** outcome-directed agentic engineering. Aparna Narayana wrote the specs, test harnesses, acceptance gates and verification loops; AI coding agents wrote much of the code; she reviewed, tested and decided what shipped.

> **Disclaimer:** this is a generic re-implementation of testing methods and harness patterns. It contains no proprietary data, no real endpoints, credentials, account identifiers or customer information, and it is not affiliated with any vendor. Point it only at systems you own or are explicitly authorised to test.

## The problem

Sandbox vendors quote startup times ('boots in under X ms') without saying the concurrency, the region, what 'ready' means or whether a command ran. A claim that survives a sales deck should survive a methodology. This tool measures the user-visible number, states its conditions, escalates concurrency only while the platform keeps up, and explains where the time goes.

## Components

| Path | What it is |
|---|---|
| `tti_bench/bench.py` | Sequential and burst TTI runs, gated escalation (10, 25, 100), owned-id cleanup |
| `tti_bench/latency.py` | Per-call network phases via curl, and lifecycle phase split |
| `tti_bench/stats.py` | Percentiles, trimmed stats, example composite score (pure functions, unit tested) |
| `tti_bench/target.py`, `config.py` | Minimal HTTP layer and environment-only configuration |
| `examples/mock_server.py` | A synthetic sandbox API so you can try the tools with no platform |
| `docs/METHODOLOGY.md` | What is timed, how bursts escalate, how to report claims honestly |
| `sample_output/` | Clearly labelled **synthetic** example result |

See [ARCHITECTURE.md](ARCHITECTURE.md) and [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

## Quick start

```bash
cp .env.example .env
python -m unittest discover -s tests          # includes an end-to-end run against the bundled mock server
python -m tti_bench.bench --plan

# try it locally against the synthetic mock API:
python examples/mock_server.py 8099 &
TARGET_BASE_URL=http://127.0.0.1:8099 TARGET_API_KEY=dummy-key-1234 python -m tti_bench.bench --sequential 3 --bursts 5 10
TARGET_BASE_URL=http://127.0.0.1:8099 TARGET_API_KEY=dummy-key-1234 python -m tti_bench.latency
```

## Configure the target

Set `TARGET_BASE_URL` and `TARGET_API_KEY` (a throwaway credential). If your API paths or response shapes differ, set `TARGET_API_PREFIX`,
`TARGET_ENDPOINTS_JSON`, `TARGET_ID_PATH` and `TARGET_STATE_PATH`. `BENCH_FIRST_COMMAND` is the command that ends the timed region;
`BENCH_TTL_SECONDS` keeps abandoned sandboxes short-lived. The latency breakdown needs the `curl` command-line tool.

All configuration comes from environment variables or a local `.env` file (ignored by git). Keys are never read from
files that are committed and never written to logs, reports or evidence.

## Safety design

- **Self-created-resource-only cleanup.** The benchmark records the id of every sandbox it creates and deletes exactly those, on exit, on error and on SIGINT/SIGTERM. It never sweeps by name pattern.
- **Redaction.** Credentials and the target host are registered with the redactor; printed summaries pass through it.
- **No key on the command line.** The latency tool hands curl its credential through `curl -K -` (stdin), so it is not visible in `ps`.
- **Gated escalation.** A burst only escalates after 100% success at the previous size.
- **Cost awareness.** Short TTLs and small default sizes; benchmarks create billable resources.

## Engineering notes

- [What broke and how I fixed it](WHAT_BROKE.md): real failures, root causes, fixes and the tests that keep them fixed.

## License

MIT, see [LICENSE](LICENSE).
