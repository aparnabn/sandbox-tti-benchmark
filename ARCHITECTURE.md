# Architecture

> **How this was built:** outcome-directed agentic engineering. Aparna Narayana wrote the specs, test harnesses, acceptance gates and verification loops; AI coding agents wrote much of the code; she reviewed, tested and decided what shipped.

## Components and data flow

```mermaid
flowchart LR
  ENV[".env / environment"] --> CFG["config.load_config()"]
  CFG --> BEN["Bench (bench.py)"]
  CFG --> LAT["Latency breakdown (latency.py)"]
  BEN -->|"threads (burst) / loop (sequential)"| TGT["Target (HTTP layer)"]
  LAT --> TGT
  LAT -->|"curl -K - (key via stdin)"| PLAT
  TGT --> PLAT[("Target platform (staging)")]
  BEN --> OWN["Owned ids"]
  OWN -->|"untimed cleanup"| TGT
  BEN --> ST["stats.py: median, p95, p99, success rate, composite"]
  LAT --> ST
  ST --> OUT["results/tti.json, results/latency.json"]
  RED["Redactor"] --> BEN
```

## One timed iteration

```mermaid
sequenceDiagram
  participant B as Bench
  participant P as Platform
  Note over B: start timer
  B->>P: create sandbox
  loop until ready or timeout
    B->>P: get state
  end
  B->>P: run first command
  Note over B: stop timer = TTI
  B->>P: delete (untimed)
```

## Burst escalation gate

```mermaid
flowchart TD
  S["Sequential baseline"] --> B10["Burst 10"]
  B10 -->|"100% success"| B25["Burst 25"]
  B10 -->|"< 100%"| STOP["Stop and report"]
  B25 -->|"100% success"| B100["Burst 100"]
  B25 -->|"< 100%"| STOP
  B100 --> REP["Report with concurrency stated on every row"]
```

## Test categories

Performance (TTI percentiles), concurrency and burst behaviour, provisioning-time split, network-phase split, reliability (success rate and error
classes per run), and cleanup hygiene (owned versus removed counts).

## Extending

Change what 'ready' means via `ready_states` in `Config`, or the timed command via `BENCH_FIRST_COMMAND`. To benchmark through an SDK rather than HTTP, replace
`target.py`: `bench.py` only needs `create`, `wait_ready`, `exec` and `delete`.
