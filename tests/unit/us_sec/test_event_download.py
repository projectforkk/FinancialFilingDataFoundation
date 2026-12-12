import json
from pathlib import Path

from financial_filing_data_foundation.us_sec.acquisition import SecAcquirer
from financial_filing_data_foundation.us_sec.discovery import (
    discover_filings,
    parse_submissions,
    verify_sec_discovery_observation,
)
from financial_filing_data_foundation.us_sec.http import SecHttpClient, SecHttpConfig, SecResponse
from financial_filing_data_foundation.us_sec.identity import sec_company
from financial_filing_data_foundation.us_sec.models import SecIssuerKind
from financial_filing_data_foundation.us_sec.package import SecPackageStore
from financial_filing_data_foundation.us_sec.errors import P11Reason, SecError
from financial_filing_data_foundation.user_cli import _parser, _validate_market_period
from financial_filing_data_foundation.mcp.catalog import McpCatalog


CIK = "0001483994"
ACCESSION = "0001104659-26-109789"


def _event_submissions() -> dict[str, object]:
    return {
        "cik": CIK,
        "fiscalYearEnd": "1231",
        "filings": {
            "recent": {
                "accessionNumber": [ACCESSION, "0001104659-26-127472"],
                "filingDate": ["2026-09-23", "2026-11-16"],
                "reportDate": ["2026-06-30", "2026-11-16"],
                "form": ["6-K", "6-K"],
                "primaryDocument": ["htht-20260923x6k.htm", "htht-20261116x6k.htm"],
            }
        },
    }


def test_parse_submissions_keeps_6k_only_for_explicit_event_discovery() -> None:
    company = sec_company(cik=CIK, ticker="HTHT")

    periodic = parse_submissions(_event_submissions(), company=company)
    events = parse_submissions(
        _event_submissions(),
        company=company,
        include_event_forms=True,
    )

    assert [candidate.form for candidate in periodic.candidates] == []
    assert [candidate.accession for candidate in events.candidates] == [ACCESSION, "0001104659-26-127472"]
    assert all(candidate.issuer_kind.value == "FPI" for candidate in events.candidates)


def test_discover_filings_selects_the_requested_6k_accession_without_period_mapping() -> None:
    company = sec_company(cik=CIK, ticker="HTHT")
    submissions = parse_submissions(
        _event_submissions(),
        company=company,
        include_event_forms=True,
    )

    matches = discover_filings(
        submissions,
        fiscal_year=2026,
        period="EVENT",
        accession=ACCESSION,
        filing_type="6-K",
    )

    assert [candidate.accession for candidate in matches] == [ACCESSION]
    assert matches[0].form == "6-K"


def test_event_discovery_rejects_a_domestic_issuer_policy() -> None:
    company = sec_company(cik=CIK, ticker="HTHT")
    submissions = parse_submissions(
        _event_submissions(),
        company=company,
        include_event_forms=True,
    )

    try:
        discover_filings(
            submissions,
            fiscal_year=2026,
            period="EVENT",
            issuer_kind=SecIssuerKind.DOMESTIC,
            accession=ACCESSION,
            filing_type="6-K",
        )
    except SecError as exc:
        assert exc.reason_code == P11Reason.P11_FORM_POLICY_MISMATCH
    else:  # pragma: no cover - the assertion is the contract
        raise AssertionError("EVENT must reject domestic issuer policy")


def _complete_submission(accession: str, filename: str, form: str = "6-K") -> bytes:
    return (
        f"<SEC-DOCUMENT>{accession}.txt : 20260923\r\n"
        f"<DOCUMENT>\r\n<TYPE>{form}\r\n<SEQUENCE>1\r\n"
        f"<FILENAME>{filename}\r\n<TEXT>\r\n"
        "<html><body><h1>Quarterly results</h1></body></html>\r\n"
        "</TEXT>\r\n</DOCUMENT>\r\n</SEC-DOCUMENT>\r\n"
    ).encode("utf-8")


def _event_acquirer(
    tmp_path: Path,
    *,
    current: dict[str, object],
    accession: str,
    filename: str,
    history: tuple[str, dict[str, object]] | None = None,
    form: str = "6-K",
) -> tuple[SecAcquirer, object, list[str]]:
    current_url = f"https://data.sec.gov/submissions/CIK{CIK}.json"
    complete_url = (
        "https://www.sec.gov/Archives/edgar/data/1483994/"
        f"{accession.replace('-', '')}/{accession}.txt"
    )
    history_url = (
        f"https://data.sec.gov/submissions/{history[0]}"
        if history is not None
        else None
    )
    calls: list[str] = []

    def transport(url: str, headers: dict[str, str], timeout: float) -> SecResponse:
        calls.append(url)
        if url == current_url:
            return SecResponse(200, {"Content-Type": "application/json"}, json.dumps(current).encode(), url)
        if history_url is not None and url == history_url:
            return SecResponse(200, {"Content-Type": "application/json"}, json.dumps(history[1]).encode(), url)
        if url == complete_url:
            return SecResponse(200, {"Content-Type": "text/plain"}, _complete_submission(accession, filename, form), url)
        raise AssertionError(url)

    client = SecHttpClient(
        SecHttpConfig(contact_email="ops@example.org"),
        transport=transport,
        sleep=lambda _: None,
    )
    return SecAcquirer(client, SecPackageStore(tmp_path / "raw-store")), sec_company(cik=CIK, ticker="HTHT"), calls


def test_sec_acquirer_downloads_event_package_and_replays_observation(tmp_path: Path) -> None:
    acquirer, company, _ = _event_acquirer(
        tmp_path,
        current=_event_submissions(),
        accession=ACCESSION,
        filename="htht-20260923x6k.htm",
    )

    result = acquirer.acquire(
        company,
        fiscal_year=2026,
        period="EVENT",
        accession=ACCESSION,
        filing_type="6-K",
    )

    assert result.package.form == "6-K"
    assert result.package.period == "EVENT"
    assert result.candidate.accession == ACCESSION
    assert result.observation is not None
    verify_sec_discovery_observation(result.observation, package=result.package)


def test_sec_acquirer_searches_historical_submissions_for_event_accession(tmp_path: Path) -> None:
    accession = "0001483994-25-000001"
    filename = "htht-20250912x6k.htm"
    history_name = "CIK0001483994-2025.json"
    current = {
        "cik": CIK,
        "fiscalYearEnd": "1231",
        "filings": {
            "recent": {
                "accessionNumber": [],
                "filingDate": [],
                "reportDate": [],
                "form": [],
                "primaryDocument": [],
            },
            "files": [
                {"name": history_name, "filingFrom": "2025-01-01", "filingTo": "2025-12-31"}
            ],
        },
    }
    history = {
        "cik": CIK,
        "accessionNumber": [accession],
        "filingDate": ["2025-09-12"],
        "reportDate": ["2025-06-30"],
        "form": ["6-K"],
        "primaryDocument": [filename],
    }
    acquirer, company, calls = _event_acquirer(
        tmp_path,
        current=current,
        accession=accession,
        filename=filename,
        history=(history_name, history),
    )

    result = acquirer.acquire(
        company,
        fiscal_year=2025,
        period="EVENT",
        accession=accession,
        filing_type="6-K",
    )

    assert result.candidate.accession == accession
    assert f"https://data.sec.gov/submissions/{history_name}" in calls


def test_cli_requires_accession_for_event_files() -> None:
    args = _parser().parse_args(
        [
            "acquire",
            "--market",
            "US",
            "--cik",
            CIK,
            "--year",
            "2026",
            "--period",
            "EVENT",
            "--filing-type",
            "6-K",
        ]
    )

    try:
        _validate_market_period(args)
    except SecError as exc:
        assert exc.reason_code == "P11_EVENT_ACCESSION_REQUIRED"
    else:  # pragma: no cover - the assertion is the contract
        raise AssertionError("EVENT requests without an accession must fail closed")


def test_cli_accepts_explicit_event_accession_and_rejects_periodic_accession() -> None:
    event_args = _parser().parse_args(
        [
            "acquire",
            "--market",
            "US",
            "--cik",
            CIK,
            "--year",
            "2026",
            "--period",
            "EVENT",
            "--filing-type",
            "6-K",
            "--accession",
            ACCESSION,
        ]
    )
    _validate_market_period(event_args)

    periodic_args = _parser().parse_args(
        [
            "acquire",
            "--market",
            "US",
            "--cik",
            CIK,
            "--year",
            "2026",
            "--period",
            "FY",
            "--accession",
            ACCESSION,
        ]
    )
    try:
        _validate_market_period(periodic_args)
    except SecError as exc:
        assert exc.reason_code == "P11_EVENT_ACCESSION_FORBIDDEN"
    else:  # pragma: no cover - the assertion is the contract
        raise AssertionError("periodic requests must not accept an event accession")


def test_cli_does_not_map_6k_to_a_standardized_period() -> None:
    args = _parser().parse_args(
        [
            "acquire",
            "--market",
            "US",
            "--cik",
            CIK,
            "--year",
            "2026",
            "--period",
            "H1",
            "--filing-type",
            "6-K",
            "--accession",
            ACCESSION,
        ]
    )
    try:
        _validate_market_period(args)
    except SecError as exc:
        assert exc.reason_code == "P11_EVENT_PERIOD_REQUIRED"
    else:  # pragma: no cover - the assertion is the contract
        raise AssertionError("6-K must use EVENT rather than an inferred period")


def test_p8_event_identity_is_unique_per_accession(tmp_path: Path) -> None:
    artifact_one = tmp_path / "event-one"
    artifact_two = tmp_path / "event-two"
    artifact_one.mkdir()
    artifact_two.mkdir()

    def row(index: int, accession: str) -> dict[str, object]:
        digest = f"{index:x}" * 64
        return {
            "document_sha256": digest,
            "package_sha256": digest,
            "source_kind": "SEC",
            "market": "US",
            "ticker": "HTHT",
            "company_id": f"US:CIK{CIK}",
            "provider_company_id": CIK,
            "cik": CIK,
            "discovery_observation_sha256": f"{index + 2:x}" * 64,
            "discovery_checked_at": "2026-12-12T00:00:00+00:00",
            "selected_accession": accession,
            "discovery_state": "UNAMBIGUOUS",
            "fact_source_mode": "INLINE_XBRL_PRIMARY",
            "package_source_provenance_sha256": f"{index + 4:x}" * 64,
            "fiscal_year": 2026,
            "filing_type": "EVENT",
            "raw_fiscal_period": "EVENT",
            "sec_artifact_dir": artifact_one.name if index == 1 else artifact_two.name,
        }

    catalog_path = tmp_path / "catalog.json"
    catalog_path.write_text(
        json.dumps(
            {
                "schema_version": "p8-mcp-catalog-v1",
                "documents": [
                    row(1, ACCESSION),
                    row(2, "0001104659-26-127472"),
                ],
            }
        ),
        encoding="utf-8",
    )

    catalog = McpCatalog.load(tmp_path, catalog_path)

    assert len(catalog.documents) == 2
    assert {document.filing_identity[3] for document in catalog.documents} == {
        f"EVENT:{ACCESSION}",
        "EVENT:0001104659-26-127472",
    }
