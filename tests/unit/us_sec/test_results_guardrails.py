"""Regression checks for the four pre-merge results safeguards."""
from datetime import date
import json
from unittest.mock import Mock

import pytest

from financial_filing_data_foundation import user_cli
from financial_filing_data_foundation.mcp.report_safe import get_company_report_context
from financial_filing_data_foundation.us_sec.http import SecHttpClient, SecHttpConfig, SecResponse
from financial_filing_data_foundation.us_sec.results import index_results, labels, save_members, summarize_results
from financial_filing_data_foundation.us_sec.source import SecSourceContainer

TITLE = "Issuer Announces First Quarter 2026 Unaudited Financial Results"
CIK = "0001737806"


@pytest.mark.parametrize("suffix", [
    " Release and Conference Call Date", " to be Released on May 15",
    " and Conference Call Date", " & Webcast Schedule", " Release Timing",
    " Will Be Announced on May 15", " — Earnings Call Invitation",
])
def test_notice_cannot_fill_quarter(suffix):
    assert labels(TITLE + suffix) == []


def test_later_call_section_does_not_hide_results():
    assert labels(TITLE + " Revenue increased. Conference Call Information")[0][:2] == (2026, "Q1")


@pytest.mark.parametrize("different", [True, False])
def test_duplicate_exhibits_preserve_evidence_and_flag_distinct_payloads(tmp_path, different):
    accession = "0001104659-26-067186"
    body = f"<SEC-DOCUMENT>{accession}.txt : 20260528\r\n"
    for i, (form, name, contents) in enumerate([
        ("6-K", "cover.htm", "Exhibit index " + TITLE),
        ("EX-99.1", "one.htm", TITLE + " Sales 100."),
        ("EX-99.2", "two.htm", TITLE + (" Sales 200." if different else " Sales 100.")),
    ], 1):
        body += (f"<DOCUMENT>\r\n<TYPE>{form}\r\n<SEQUENCE>{i}\r\n<FILENAME>{name}\r\n"
                 f"<TEXT>\r\n<html><body>{contents}</body></html>\r\n</TEXT>\r\n</DOCUMENT>\r\n")
    source = SecSourceContainer.from_bytes((body + "</SEC-DOCUMENT>\r\n").encode(),
                                           cik=CIK, accession=accession)
    matches = index_results(source, "cover.htm")
    assert {m["filename"] for m in matches} == {"one.htm", "two.htm"}
    save_members(source, matches, tmp_path)
    for m in matches:
        assert (tmp_path / "members" / source.source_container_sha256 / m["filename"]).read_bytes() == (
            source.body[m["payload_start"]:m["payload_end"]])
    events = [{"accession": accession, "form": "6-K", "matches": matches}]
    summary = summarize_results([2026], events, [], date(2026, 5, 28), "1231")
    assert summary["coverage"] == {"2026-Q1": [accession]}
    assert summary["review"] == (["2026-Q1"] if different else [])


@pytest.mark.parametrize("code,reason", [(403, "P11_SEC_ACCESS_DENIED"), (429, "P11_SEC_RATE_LIMITED")])
@pytest.mark.parametrize("stage", ["current", "history", "source"])
def test_blocked_request_stops_batch(tmp_path, monkeypatch, capsys, code, reason, stage):
    recent = {
        "accessionNumber": ["0001104659-22-049283", "0001104659-23-049927"],
        "filingDate": ["2022-04-25", "2023-04-26"],
        "reportDate": ["2021-12-31", "2022-12-31"],
        "form": ["20-F", "20-F"], "primaryDocument": ["one.htm", "two.htm"],
    }
    filings = {"recent": recent}
    if stage == "history":
        filings["files"] = [{"name": "CIK0001737806-2021.json",
                             "filingFrom": "2021-01-01", "filingTo": "2022-12-31"}]
    current = {"cik": CIK, "fiscalYearEnd": "1231", "filings": filings}
    calls = []

    def transport(url, *args, **kwargs):
        kind = ("source" if url.endswith(".txt") else
                "current" if url.endswith(f"CIK{CIK}.json") else "history")
        calls.append(kind)
        if kind == stage and (stage == "source" or calls.count(kind) == 2):
            return SecResponse(code, {}, b"", url)
        payload = current if kind == "current" else {key: [] for key in recent}
        return SecResponse(200, {"Content-Type": "application/json"}, json.dumps(payload).encode(), url)

    client = SecHttpClient(SecHttpConfig(contact_email="ops@example.org", max_attempts=1),
                           transport=transport, sleep=lambda _: None)
    monkeypatch.setenv("FFDF_ROOT", str(tmp_path))
    monkeypatch.setenv("FFDF_SEC_CONTACT_EMAIL", "ops@example.org")
    monkeypatch.setattr(user_cli, "SecHttpClient", lambda *a, **kw: client)
    assert user_cli.main(["acquire-results", "--market", "US", "--cik", CIK,
                          "--from-year", "2021", "--to-year", "2022"]) == 6
    manifest = json.loads(capsys.readouterr().out)
    assert calls == {"current": ["current", "current"],
                     "history": ["current", "history", "current", "history"],
                     "source": ["current", "current", "source"]}[stage]
    assert manifest["status"] == "REVIEW_REQUIRED"
    assert [(e["year"], e["reason"]) for e in manifest["errors"]] == [(2021, reason)]


@pytest.mark.parametrize("periods,expected", [
    (["EVENT", "EVENT"], None), (["FY", "EVENT"], "FY"), (["FY", "Q1"], "Q1"),
])
def test_latest_periodic_ignores_event_without_hiding_it(periods, expected):
    service = Mock()
    rows = [{"fiscal_year": 2025 + i, "filing_type": period, "document_sha256": str(i) * 64}
            for i, period in enumerate(periods)]
    service.list_documents.return_value = {"data": {"documents": rows}}
    service.get_document_summary_internal.return_value = dict(
        validation_status="PASS", compatibility_status="COMPATIBLE", blocking_issue_count=0,
        review_issue_count=0, warning_issue_count=0, reuse_eligible=True)
    data = get_company_report_context(service, "US", "PDD")["data"]
    assert data["total"] == len(rows)
    assert (data["latest_filing"] or {}).get("filing_type") == expected


@pytest.mark.parametrize("quarter,annual,valid", [
    ("2025", "2025", True), ("2025", "202 5", True), ("", "2025", True),
    ("2024", "2025", False), ("", "202 5", False),
])
def test_combined_fourth_quarter_requires_consistent_years(quarter, annual, valid):
    text = f"Issuer Announces Fourth Quarter {quarter} and Fiscal Year {annual} Unaudited Financial Results"
    assert [(y, p) for y, p, _ in labels(text)] == ([(2025, "Q4")] if valid else [])


@pytest.mark.parametrize("quarter,end,months,period", [
    ("Second", "June 30", "six", "H1"), ("Third", "September 30", "nine", "9M"),
])
def test_cumulative_columns_must_correspond_to_release(quarter, end, months, period):
    title = f"Issuer Announces {quarter} Quarter 2026 Financial Results"
    header = (f"Condensed Consolidated Statements of Income (Amounts in millions) "
              f"For the three months ended {end}, For the {months} months ended {end}, "
              "2025 2026 2025 2026")
    combined = labels(title + " " + header)
    assert len(combined) == 2 and combined[-1] == (2026, period, header)
    for invalid in (header[:-5], header.replace("2026", "2024"), header.replace(end, "March 31", 1),
                    header.replace("2025 2026", "2024 2025"), header.split(") ")[1]):
        assert len(labels(title + " " + invalid)) == 1
    assert labels(header) == []


def test_rate_limit_longer_than_remaining_budget_preserves_reason():
    from financial_filing_data_foundation.us_sec.errors import SecError

    transport = Mock(spec=[], side_effect=lambda url, *a: SecResponse(429, {"Retry-After": "60"}, b"", url))
    client = SecHttpClient(SecHttpConfig(contact_email="ops@example.org", max_attempts=2,
                                         timeout_seconds=5, total_timeout_seconds=5),
                           transport=transport, sleep=lambda _: None)
    with pytest.raises(SecError) as error:
        client.fetch("https://data.sec.gov/submissions/CIK0001737806.json")
    assert error.value.reason_code == "P11_SEC_RATE_LIMITED"
    assert transport.call_count == 1
