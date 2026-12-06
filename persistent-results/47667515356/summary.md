# Cloud Sandbox Functional Worker

- Started: 2026-12-06T15:32:36.244431+00:00
- Finished: 2026-12-06T15:32:38.187785+00:00
- Total duration: 1.943 seconds
- Tasks: 2
- Parallel workers requested: 2
- Maximum simultaneous task processes: 2
- Successful: 1
- Failed: 1
- Timed out: 0

| Task | Status | Attempts | Duration | Exit | Artifacts |
|---|---:|---:|---:|---:|---:|
| site-preflight | success | 1 | 1.934 s | 0 | 1 |
| homepage-inventory | failed | 1 | 0.046 s | 1 | 0 |

## Details

### Read-only Site Handler preflight (site-preflight)
- Attempts used: 1
- Logs: tasks/site-preflight/stdout.log and tasks/site-preflight/stderr.log
- Artifacts: tasks/site-preflight/artifacts/site-handler-preflight.json

### Read homepage and CSS snapshots (homepage-inventory)
- Error: Task process exited with code 1.
- Attempts used: 1
- Logs: tasks/homepage-inventory/stdout.log and tasks/homepage-inventory/stderr.log
