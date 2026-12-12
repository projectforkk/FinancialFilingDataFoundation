"""Verify PDD's December 12, 2026 SEC snapshot offline against the first and final manifests."""
import base64
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

from financial_filing_data_foundation.us_sec.discovery import (
    SecDiscoveryObservation, verify_sec_discovery_observation,
)
from financial_filing_data_foundation.us_sec.package import SecPackageStore
from financial_filing_data_foundation.us_sec.results import index_results
from financial_filing_data_foundation.us_sec.source import (
    SecPackageSourceProvenanceStore, SecSourceContainerStore, replay_package_source_provenance,
)

CIK = "0001737806"


def sha(body):
    return hashlib.sha256(body).hexdigest()


def check(first_path, final_path):
    if not __debug__:
        raise RuntimeError("Enable assertions for verification")
    first, final = [json.loads(f.read_bytes()) for f in (first_path, final_path)]
    ingest = final_path.resolve().parents[3]
    store = SecPackageStore(ingest / "raw-store")
    sources = SecSourceContainerStore(store.root)
    proofs = SecPackageSourceProvenanceStore(store.root)
    db = sqlite3.connect((ingest / "registry.sqlite").as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    for batch, state in ((first, "DOWNLOADED"), (final, "REUSED_LOCAL")):
        assert (batch["ticker"], batch["cik"], batch["as_of"]) == ("PDD", CIK, "2026-12-12")
        assert (batch["from_year"], batch["to_year"]) == (2021, 2026)
        assert not batch["errors"] and batch["candidate_count"] == 51
        assert len(batch["annuals"]) == 5 and len(batch["events"]) == 46
        assert all(row["status"] == state for row in batch["events"] + batch["annuals"])
    assert final["status"] == "COMPLETE" and not final["missing"] and not final["review"]
    assert final["future"] == ["2026-Q4", "2026-FY"]
    old = {r["accession"]: r for r in first["events"] + first["annuals"]}
    rows = final["events"] + final["annuals"]
    doc, = json.loads(db.execute(
        "SELECT source_documents_json FROM sec_discovery_observations WHERE observation_sha256=?",
        (rows[0]["observation_sha256"],),
    ).fetchone()[0])
    snapshot = base64.b64decode(doc["body_b64"], validate=True)
    assert sha(snapshot) == doc["sha256"]
    sec = json.loads(snapshot)
    assert int(sec["cik"]) == int(CIK) and "PDD" in sec["tickers"] and not sec["filings"]["files"]
    recent = sec["filings"]["recent"]
    expected = {}
    for i, form in enumerate(recent["form"]):
        filed, end = recent["filingDate"][i], recent["reportDate"][i]
        if ((form in {"6-K", "6-K/A"} and "2021-01-01" <= filed <= final["as_of"]) or
                (form in {"20-F", "20-F/A", "40-F", "40-F/A"} and "2021" <= end[:4] <= "2026")):
            expected[recent["accessionNumber"][i]] = (form, filed, end, recent["primaryDocument"][i])
    assert len(expected) == 51 and set(expected) == set(old) == {r["accession"] for r in rows}
    coverage, files = {}, set()
    members = 0
    for r in rows:
        acc = r["accession"]
        primary = Path(r["primary_path"])
        assert expected[acc] == (r["form"], r["filing_date"], r["report_date"], primary.name)
        for field in ("package_sha256", "source_sha256", "provenance_sha256", "bytes", "source_url"):
            assert r[field] == old[acc][field]
        event = r["form"] == "6-K"
        slot = "EVENT" if event else "FY"
        assert r["year"] == int(r["filing_date" if event else "report_date"][:4])
        assert db.execute(
            "SELECT COUNT(*) FROM sec_filing_bindings WHERE company_id=? AND accession=? AND "
            "package_sha256=? AND fiscal_year=? AND raw_fiscal_period=? AND binding_status='SOURCE_CONFIRMED'",
            ("US:CIK" + CIK, acc, r["package_sha256"], r["year"], slot),
        ).fetchone()[0] == 1
        package = store.load(r["package_sha256"])
        proof = replay_package_source_provenance(package, sources, proofs)
        assert proof.provenance_sha256 == r["provenance_sha256"]
        assert proof.source_container_sha256 == r["source_sha256"]
        source = sources.load(r["source_sha256"])
        assert source.body == Path(r["source_path"]).read_bytes()
        assert sha(source.body) == r["source_sha256"] and len(source.body) == r["bytes"]
        record = db.execute("SELECT * FROM sec_discovery_observations WHERE observation_sha256=?",
                            (r["observation_sha256"],)).fetchone()
        verify_sec_discovery_observation(
            SecDiscoveryObservation.from_registry_row(record), package=package, registry_row=record,
            expected_cik=CIK, expected_period=slot, expected_fiscal_year=r["year"],
            expected_accession=acc, expected_observation_sha256=r["observation_sha256"],
        )
        members += len(package.members)
        if not event:
            assert r["form"] == "20-F" and r["report_date"] == str(r["year"]) + "-12-31"
            coverage[str(r["year"]) + "-FY"] = [acc]
            files.add(primary)
            continue
        matches = [x for x in index_results(source, primary.name) if 2021 <= x["year"] <= 2026]
        assert matches == [{k: v for k, v in x.items() if k != "member_path"} for x in r["matches"]]
        for x in r["matches"]:
            path = Path(x["member_path"])
            body = source.body[x["payload_start"]:x["payload_end"]]
            assert path.read_bytes() == body and sha(body) == x["member_sha256"]
            coverage.setdefault(str(x["year"]) + "-" + x["period"], []).append(acc)
            files.add(path)
    db.close()
    assert len(files) == 28 and coverage == final["coverage"]
    periods = {f"{y}-{p}" for y in range(2021, 2027) for p in ("Q1", "Q2", "H1", "Q3", "9M", "Q4", "FY")}
    assert set(coverage) == periods - {"2026-Q4", "2026-FY"}
    assert all(len(ids) == 1 for ids in coverage.values())
    for year in range(2021, 2027):
        assert coverage[f"{year}-Q2"] == coverage[f"{year}-H1"]
        assert coverage[f"{year}-Q3"] == coverage[f"{year}-9M"]
    print("PASS", len(rows), sum(r["bytes"] for r in rows), members, len(coverage), len(files))
    print("SEC snapshot", sha(snapshot))
    for path in (first_path, final_path):
        print(path.name, sha(path.read_bytes()))


if __name__ == "__main__":
    check(Path(sys.argv[1]), Path(sys.argv[2]))
