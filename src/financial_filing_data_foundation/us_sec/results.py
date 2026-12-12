"""Index explicit financial-results disclosures without changing SEC filing slots."""
from __future__ import annotations

import hashlib
import re
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

from .errors import P11Reason, SecError
from .source import SecSourceContainer, parse_sec_submission


_QUARTERS = {"first": "Q1", "second": "Q2", "third": "Q3", "fourth": "Q4"}
_VERB = r"\b(?:reports|announces|announced|reported)\s+(?:its\s+)?(?:unaudited\s+)?"
_Q = r"(?P<q>(?:first|second|third|fourth)[ -]quarter|Q[1-4])"
_EXTRA = r"(?P<extra>\s+(?:and|&)\s+(?:the\s+)?(?:full[- ]year|interim|first half))?"
_YEAR = r"(?:fiscal\s+)?(?P<year>20\d{2})"
_RESULTS = r"(?:unaudited\s+)?financial (?:and operating )?results\b"
_RELEASES = tuple(re.compile(_VERB + pattern, re.I) for pattern in (
    r"(?P<q>fourth[ -]quarter|Q4)(?:\s+(?P<quarter_year>20\d{2}))?"
    r"\s+(?P<extra>(?:and|&) fiscal year)\s+(?P<year>20\d\s?\d)\s+" + _RESULTS,
    _Q + _EXTRA + r"\s+(?:of\s+)?" + _YEAR + r"\s+" + _RESULTS,
    _YEAR + r"\s+" + _Q + _EXTRA + r"\s+" + _RESULTS,
    _RESULTS + r"\s+for (?:the )?" + _Q + _EXTRA + r"\s+(?:of\s+)?" + _YEAR + r"\b",
))
_NOTICE_SUFFIX = re.compile(
    r"[\s,:;–—-]+(?:(?:and|&)\s+)?"
    r"(?:(?:to|will)\s+be\s+(?:released|announced|published|reported)|"
    r"release(?:\s+(?:date|timing|schedule|and|&|on))?|"
    r"(?:earnings|conference|investor)\s+call|schedule|webcast|on|date)\b", re.I,
)
_STATEMENT = re.compile(
    r"\b(?:financial statements|statements of (?:comprehensive income|cash flows|operations))"
    r"\s+for the (six|nine) months ended (June 30|September 30),?\s+"
    r"(20\d{2})(?:\s+and\s+(20\d{2}))?\b", re.I,
)
_CUMULATIVE = re.compile(
    r"\b(?:condensed )?consolidated statements of (?:income(?:/ ?\(loss\))?|cash flows|operations)"
    r"(?: \([^)]{1,120}\))? for the three months ended (?P<end>June 30|September 30),? "
    r"for the (?P<months>six|nine) months ended (?P=end),? "
    r"(?P<prior>20\d{2}) (?P<current>20\d{2}) (?P=prior) (?P=current)\b", re.I,
)


def labels(text: str) -> list[tuple[int, str, str]]:
    """Match explicit results headings, retaining the reported period separate from filing year."""
    for pattern in _RELEASES:
        match = pattern.search(text[:2500])
        if not match:
            continue
        if _NOTICE_SUFFIX.match(text, match.end()):
            return []
        q = match["q"].lower().replace("-", " ").split()[0]
        quarter = _QUARTERS.get(q, q.upper())
        # A split year in a combined heading needs corroboration from the quarter.
        year_text = match["year"].replace(" ", "")
        quarter_year = match.groupdict().get("quarter_year")
        if (quarter_year or " " in match["year"]) and quarter_year != year_text:
            return []
        year = int(year_text)
        found = [(year, quarter, match.group())]
        if match["extra"]:
            half = re.search(r"interim|first half", match["extra"], re.I)
            if quarter != ("Q2" if half else "Q4"):
                return []
            if half:
                found.append((year, "H1", match.group()))
        elif quarter in {"Q2", "Q3"}:
            for table in _CUMULATIVE.finditer(text):
                key = (quarter, table["end"].lower(), table["months"].lower())
                period = {("Q2", "june 30", "six"): "H1", ("Q3", "september 30", "nine"): "9M"}.get(key)
                if period and int(table["prior"]) == year - 1 and int(table["current"]) == year:
                    found.append((year, period, table.group()))
                    break
        return found
    match = _STATEMENT.search(text)
    if match:
        months, end, first, second = match.groups()
        period = {("six", "june 30"): "H1", ("nine", "september 30"): "9M"}.get(
            (months.lower(), end.lower())
        )
        if period and (not second or int(second) == int(first) + 1):
            return [(int(second or first), period, match.group())]
    return []


class _VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if not self.hidden and tag in {"head", "script", "style", "ix:header", "ix:hidden"}:
            self.hidden = tag

    def handle_endtag(self, tag):
        if tag == self.hidden:
            self.hidden = None

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def index_results(source: SecSourceContainer, primary: str) -> list[dict]:
    inventory = parse_sec_submission(source.body, cik=source.cik, accession=source.accession)
    evidence = []
    # Inspect exhibits first. Index the actual disclosure ahead of a cover's exhibit list.
    for doc in sorted(inventory.documents, key=lambda d: d.filename == primary):
        if doc.filename != primary and not doc.document_type.upper().startswith("EX-99"):
            continue
        if not doc.filename.lower().endswith((".htm", ".html", ".xhtml", ".txt")):
            continue
        body = doc.payload(source.body)
        parser = _VisibleText()
        parser.feed(body.decode("utf-8-sig"))
        parser.close()
        text = " ".join(" ".join(parser.parts).replace("\u200b", " ").split())
        for year, period, quote in labels(text):
            kind = "STATEMENT" if _STATEMENT.fullmatch(quote) or _CUMULATIVE.fullmatch(quote) else "RELEASE"
            # Suppress cover references, never a second matching exhibit.
            if doc.filename == primary and any(
                (row["year"], row["period"], row["kind"]) == (year, period, kind)
                for row in evidence
            ):
                continue
            evidence.append({
                "year": year, "period": period, "quote": quote,
                "kind": kind,
                "filename": doc.filename, "member_sha256": hashlib.sha256(body).hexdigest(),
                "payload_start": doc.payload_start, "payload_end": doc.payload_end,
            })
    return evidence


def save_members(source: SecSourceContainer, matches: list[dict], folder: Path) -> None:
    """Make readable copies of verified SGML payloads without changing package identity."""
    for match in matches:
        target = folder / "members" / source.source_container_sha256 / match["filename"]
        target.resolve().relative_to(folder.resolve())
        target.parent.mkdir(parents=True, exist_ok=True)
        body = source.body[match["payload_start"]:match["payload_end"]]
        if hashlib.sha256(body).hexdigest() != match["member_sha256"]:
            raise SecError(P11Reason.P11_MEMBER_HASH_MISMATCH, "results exhibit hash mismatch")
        try:
            with target.open("xb") as out:
                out.write(body)
        except FileExistsError:
            if target.read_bytes() != body:
                raise SecError(P11Reason.P11_SOURCE_DRIFT, "existing results exhibit differs")
        match["member_path"] = str(target)


def summarize_results(years, events, annuals, today: date, fiscal_year_end):

    coverage, missing, future, review = {}, [], [], []
    seen = {}
    for row in annuals:
        coverage.setdefault(f"{row['year']}-FY", []).append(row["accession"])
    for row in events:
        for match in row["matches"]:
            key = f"{match['year']}-{match['period']}"
            accessions = coverage.setdefault(key, [])
            if row["accession"] not in accessions:
                accessions.append(row["accession"])
            identity = (key, match["kind"])
            evidence = (row["accession"], match.get("member_sha256"))
            if row["form"].endswith("/A") or seen.setdefault(identity, evidence) != evidence:
                review.append(key)
    # Period boundaries are used only for the completeness check.
    # Never infer a label from filingDate or reportDate.
    for year in years:
        for period, month, day in (("Q1", 3, 31), ("Q2", 6, 30), ("H1", 6, 30),
                                   ("Q3", 9, 30), ("Q4", 12, 31), ("FY", 12, 31)):
            key = f"{year}-{period}"
            if fiscal_year_end == "1231" and date(year, month, day) > today:
                future.append(key)
                if key in coverage:
                    review.append(key)
            elif key not in coverage:
                missing.append(key)
    return {"coverage": coverage, "missing": missing, "future": future, "review": sorted(set(review))}
