# Regional raw-data readiness

`apps/api/scripts/regional_readiness.py` audits the 17 requested regions. It resolves
current codes from official A1 `ldongCode2`; local-only mode labels codes unverified.
It matches both current and legacy province names without changing REGION/config.
City totals include parent and district rows; collection uses the district leaves.

From `apps/api`:

```powershell
.venv/Scripts/python.exe scripts/regional_readiness.py --local-db --live
.venv/Scripts/python.exe scripts/regional_readiness.py --local-db --collect --max-calls 80
.venv/Scripts/python.exe -m pytest tests/test_regional_readiness.py -q -p no:cacheprovider
```

`--local-db` only translates compose host `db` to its published `127.0.0.1` port for
this process. Omit it inside the API container. The default JSON output is ignored
under `exports/regional-readiness/`; other output paths must also be git-ignored.

Audit-only mode makes no network calls. `--live` records official region responses
in API_FETCH_LOG for durable API-budget accounting. `--collect` additionally calls
the existing `collect_places_of_region` only for empty leaf regions. Each leaf is
bounded to one 100-row page by default. Pagination stops are reported as partial;
nonempty regions are preserved. This is a readiness sample, not a complete crawl.

Sejong is a city-level API code, not a dong code. Only rows with explicit `세종동`
in their address are inserted and counted for this target. Regional metrics retain
their city-level scope. A missing address match is a scope/coverage blocker; no
nearby boundary is guessed. The full fetched page is retained as official raw data.

Two missing raw `detailCommon2` overviews per target are fetched by default and
retained in API_FETCH_LOG. PLACE has no overview column. These are raw source
descriptions; this script never creates chunks, embeddings, or calls an LLM.
Existing chunk metadata is counted by read-only SQL. Theme/media/metric coverage
is reported, not generated. Cafe counts use food classification prefix `FD05`;
unclassified food rows are separately reported and included in the restaurant count.

The hard run budget includes HTTP retries. The daily guard counts persisted retry
attempts across both UTC and Korea daily windows conservatively, using the configured
80%-style stop ratio. An advisory lock serializes this script, but other collectors
do not honor its lock: coordinate concurrent A1 work. Upstream auth/quota exceptions
stop collection. No secret/URL-bearing exception messages appear in reports.

The JSON includes before/after counts, live codes, API page totals, missing categories,
missing raw descriptions, coordinate gaps, existing evidence counts and blockers.
Missing categories or descriptions remain explicit even when the run itself succeeds.
