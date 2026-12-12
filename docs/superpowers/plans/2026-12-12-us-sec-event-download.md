# Plan: Complete US SEC financial-filing downloads

**Goal:** Extend the accepted FFDF US SEC provider so foreign-private-issuer `6-K` and `6-K/A` filings can be downloaded deterministically from SEC complete submissions, while preserving the existing periodic filing behavior and refusing unsafe period guessing.

**Architecture:** Keep periodic slots (`10-K`/`10-Q`/`20-F`/`40-F`) unchanged. Add an explicit accession-level event request using `period=EVENT`; discover the exact candidate from SEC current/history submissions, persist the same immutable discovery/source/provenance chain, register the package as `EVENT`, and let the existing ingest validation decide research readiness.

**Tech Stack:** Python 3.14 main runtime, pytest, stdlib HTTP subprocess runtime, SQLite Registry, existing SEC package/source/provenance artifacts.

## Constraints and review focus

- Preserve all dirty user files and do not modify original source documents.
- No automatic `6-K` → `Q1/H1/Q3` mapping.
- No network access in unit tests; all new tests use deterministic fixtures.
- Keep all test basetemp/evidence under `workspace/` in this project.
- Existing CN/HK and US periodic contracts must remain green.
- Final verification must use fresh command output, not inferred status.

## Task 1: Freeze the event-download contract and test fixtures

**Files:** `design/41-p11-us-sec-event-download-scope.md`, `tests/unit/us_sec/test_event_download.py`, `tests/unit/us_sec/test_identity_policy.py`

1. Add fixture submissions containing one `6-K` and one `6-K/A`, including a historical submissions chunk.
2. Add failing tests for exact accession discovery, form matching, `EVENT` package identity, and history lookup.
3. Add failing tests for invalid CLI combinations and explicit rejection of implicit period mapping.
4. Run only the new/updated tests and confirm they fail for the missing event behavior.

## Task 2: Extend SEC submissions and discovery for exact events

**Files:** `src/financial_filing_data_foundation/us_sec/discovery.py`, `src/financial_filing_data_foundation/us_sec/models.py`, `src/financial_filing_data_foundation/us_sec/policy.py`, `src/financial_filing_data_foundation/us_sec/errors.py`

1. Add `EVENT` history selection with a deterministic complete source set.
2. Parse `6-K`/`6-K/A` only for event requests, without changing periodic candidate selection.
3. Add exact accession/form event discovery and make discovery observation replay reconstruct the same event candidate.
4. Map `6-K` to FPI issuer kind for package identity only; do not infer a fiscal period.
5. Run the focused discovery tests and the existing discovery suite.

## Task 3: Reuse the immutable acquisition/package/provenance path

**Files:** `src/financial_filing_data_foundation/us_sec/acquisition.py`, `src/financial_filing_data_foundation/us_sec/identity.py`, `src/financial_filing_data_foundation/us_sec/package.py`, `src/financial_filing_data_foundation/us_sec/registry.py`

1. Add normalized accession validation.
2. Extend `SecAcquirer` with an explicit event request while preserving the periodic method contract.
3. Build `EVENT` packages from the same SEC complete-submission source container and persist the same provenance evidence.
4. Ensure local reuse and source-drift rules apply to event packages.
5. Run the acquisition, package, source, provenance, and registry tests.

## Task 4: Expose the event path through the user CLI

**Files:** `src/financial_filing_data_foundation/user_cli.py`, `tests/unit/us_sec/test_cli_runtime.py`, `tests/unit/us_sec/test_full_design_repair_135_139.py`, `docs/FFDF_User_CLI.md`, `README.md`

1. Add `EVENT` and `--accession` to the CLI surface.
2. Validate event combinations before network access and return stable reason codes.
3. Route event `acquire`, `ingest`, and `status` through the exact accession path; never silently select a 6-K.
4. Add user-facing US examples and local environment instructions, including `FFDF_SEC_CONTACT_EMAIL`.
5. Preserve the compatibility-only `FFDF_P11_US_DEV` helper without using it as the production CLI bypass.

## Task 5: Verify and record the local deployment

**Files:** `development/229-p11-us-event-download-evidence.md`, `PROJECT_STATUS.md` only if the evidence requires a status correction

1. Run compileall and focused event/US SEC tests with explicit project-local basetemp.
2. Run the full unit suite with an explicit project-local basetemp.
3. Run `git diff --check` and inspect the final status/diff for unrelated changes.
4. Run the local CLI help/validation smoke checks without downloading a live filing unless separately requested.
5. Record exact commands, exit codes, test counts, environment checks, and any limitations in the development evidence.
