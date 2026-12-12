"""Replay the HTHT 2026-12-12 download acceptance offline, using the two local manifests."""
import base64
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

from financial_filing_data_foundation.us_sec.discovery import (
    SecDiscoveryObservation, verify_sec_discovery_observation,
)
from financial_filing_data_foundation.us_sec.package import SecPackageStore
from financial_filing_data_foundation.us_sec.source import (
    SecPackageSourceProvenanceStore, SecSourceContainerStore, replay_package_source_provenance,
)


def digest(body):
    return hashlib.sha256(body).hexdigest()


def check(cold_path, warm_path):
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    cold, warm = (json.loads(f.read_bytes()) for f in (cold_path, warm_path))
    ingest = cold_path.resolve().parents[3]
    raw = ingest / "raw-store"
    packages = SecPackageStore(raw)
    sources = SecSourceContainerStore(raw)
    attestations = SecPackageSourceProvenanceStore(raw)
    conn = sqlite3.connect((ingest / "registry.sqlite").as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    rows = cold["events"] + cold["annuals"]
    by_id = {r["accession"]: r for r in rows}
    assert len(by_id) == len(rows) == 128
    for manifest, status in ((cold, "DOWNLOADED"), (warm, "REUSED_LOCAL")):
        assert (manifest["ticker"], manifest["cik"], manifest["as_of"]) == ("HTHT", "0001483994", "2026-12-12")
        assert (manifest["from_year"], manifest["to_year"]) == (2021, 2026)
        assert manifest["status"] == "COMPLETE" and manifest["candidate_count"] == 128
        assert not any(manifest[k] for k in ("errors", "missing", "review"))
        assert manifest["future"] == ["2026-Q4", "2026-FY"]
        assert manifest["coverage"] == cold["coverage"]
        assert len(manifest["events"]) == 123 and len(manifest["annuals"]) == 5
        batch = manifest["events"] + manifest["annuals"]
        assert set(by_id) == {r["accession"] for r in batch}
        for r in batch:
            assert r["status"] == status
            assert dict(r, status="DOWNLOADED", observation_sha256=by_id[r["accession"]]["observation_sha256"]) == by_id[r["accession"]]
    # Compare against the original SEC column arrays without the application discovery filters.
    doc, = json.loads(conn.execute(
        "SELECT source_documents_json FROM sec_discovery_observations WHERE observation_sha256=?",
        (rows[0]["observation_sha256"],),
    ).fetchone()[0])
    data = base64.b64decode(doc["body_b64"], validate=True)
    assert digest(data) == doc["sha256"]
    sec = json.loads(data)
    assert int(sec["cik"]) == 1483994 and "HTHT" in sec["tickers"] and not sec["filings"]["files"]
    recent = sec["filings"]["recent"]
    expected = {}
    for i, form in enumerate(recent["form"]):
        filed, end = recent["filingDate"][i], recent["reportDate"][i]
        event = form in ("6-K", "6-K/A") and "2021-01-01" <= filed <= cold["as_of"]
        annual = form in ("20-F", "20-F/A", "40-F", "40-F/A") and "2021" <= end[:4] <= "2026"
        if event or annual:
            expected[recent["accessionNumber"][i]] = (form, filed, end, recent["primaryDocument"][i])
    assert set(expected) == set(by_id)
    covered = {}
    report_files = []
    members = 0
    for acc, r in by_id.items():
        primary = Path(r["primary_path"])
        assert (r["form"], r["filing_date"], r["report_date"], primary.name) == expected[acc]
        event = r["form"] == "6-K"
        assert event or (r["form"] == "20-F" and r["report_date"] == str(r["year"]) + "-12-31")
        if event:
            assert str(r["year"]) == r["filing_date"][:4]
        slot = "EVENT" if event else "FY"
        assert conn.execute(
            "SELECT COUNT(*) FROM sec_filing_bindings WHERE company_id=? AND accession=? "
            "AND package_sha256=? AND fiscal_year=? AND raw_fiscal_period=? AND binding_status='SOURCE_CONFIRMED'",
            ("US:CIK0001483994", acc, r["package_sha256"], r["year"], slot),
        ).fetchone()[0] == 1
        body = Path(r["source_path"]).read_bytes()
        assert len(body) == r["bytes"] and digest(body) == r["source_sha256"]
        package = packages.load(r["package_sha256"])
        prov = replay_package_source_provenance(package, sources, attestations)
        assert prov.provenance_sha256 == r["provenance_sha256"]
        assert prov.source_container_sha256 == r["source_sha256"]
        record = conn.execute("SELECT * FROM sec_discovery_observations WHERE observation_sha256=?",
                              (r["observation_sha256"],)).fetchone()
        verify_sec_discovery_observation(
            SecDiscoveryObservation.from_registry_row(record), package=package, registry_row=record,
            expected_cik="0001483994", expected_period=slot, expected_fiscal_year=r["year"],
            expected_accession=acc, expected_observation_sha256=r["observation_sha256"],
        )
        locators = conn.execute("SELECT * FROM sec_package_member_locators WHERE provenance_sha256=?",
                                (prov.provenance_sha256,)).fetchall()
        assert len(locators) == len(package.members)
        for loc in locators:
            payload = body[loc["payload_start"]:loc["payload_end"]]
            assert digest(payload) == loc["member_sha256"]
            assert (primary.parent / loc["relative_name"]).read_bytes() == payload
            members += 1
        if not event:
            covered.setdefault(str(r["year"]) + "-FY", []).append(acc)
            report_files.append(primary)
        for match in r["matches"]:
            covered.setdefault(str(match["year"]) + "-" + match["period"], []).append(acc)
            payload = body[match["payload_start"]:match["payload_end"]]
            path = Path(match["member_path"])
            assert path.read_bytes() == payload and digest(payload) == match["member_sha256"]
            report_files.append(path)
    assert covered == cold["coverage"]
    periods = {f"{y}-{p}" for y in range(2021, 2027) for p in ("Q1", "Q2", "Q3", "Q4", "H1", "FY")}
    assert set(covered) == (periods - {"2026-Q4", "2026-FY"}) | {"2022-9M"}
    for key, accessions in covered.items():
        assert len(accessions) == (2 if key.endswith("-H1") and int(key[:4]) >= 2023 else 1)
    assert len(set(report_files)) == 33
    conn.close()
    print("PASS", len(rows), sum(r["bytes"] for r in rows), members, len(covered), len(set(report_files)))
    print("SEC snapshot", digest(data))
    for path in (cold_path, warm_path):
        print(path.name, digest(path.read_bytes()))


if __name__ == "__main__":
    check(Path(sys.argv[1]), Path(sys.argv[2]))
