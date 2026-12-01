"""Deterministic extraction of Indian statutory references and law-report citations.

This runs on every document regardless of AI availability. It is also what drives the
old-law -> new-law mapping, because those results must come from the text, not from a model.
"""

import re
from dataclasses import dataclass

# Canonical act code -> pattern. Order matters: longer / more specific codes first.
_ACTS: list[tuple[str, str]] = [
    ("BNSS", r"B\.?\s?N\.?\s?S\.?\s?S\b\.?|Bharatiya\s+Nagarik\s+Suraksha\s+Sanhita"),
    ("BNS", r"B\.?\s?N\.?\s?S\b\.?|Bharatiya\s+Nyaya\s+Sanhita"),
    ("BSA", r"B\.?\s?S\.?\s?A\b\.?|Bharatiya\s+Sakshya\s+Adhiniyam"),
    ("CrPC", r"Cr\.?\s?P\.?\s?C\b\.?|Code\s+of\s+Criminal\s+Procedure"),
    ("CPC", r"C\.?\s?P\.?\s?C\b\.?|Code\s+of\s+Civil\s+Procedure"),
    ("IPC", r"I\.?\s?P\.?\s?C\b\.?|Indian\s+Penal\s+Code|Penal\s+Code"),
    ("IEA", r"(?:Indian\s+)?Evidence\s+Act"),
    ("NI Act", r"N\.?\s?I\.?\s+Act|Negotiable\s+Instruments\s+Act"),
    ("NDPS Act", r"N\.?\s?D\.?\s?P\.?\s?S\.?\s+Act|Narcotic\s+Drugs\s+and\s+Psychotropic\s+Substances\s+Act"),
    ("POCSO Act", r"POCSO\s+Act|Protection\s+of\s+Children\s+from\s+Sexual\s+Offences\s+Act"),
    ("IT Act", r"I\.?\s?T\.?\s+Act|Information\s+Technology\s+Act"),
    ("Specific Relief Act", r"Specific\s+Relief\s+Act"),
    ("Limitation Act", r"Limitation\s+Act"),
    ("Arbitration Act", r"Arbitration\s+and\s+Conciliation\s+Act"),
    ("Hindu Marriage Act", r"Hindu\s+Marriage\s+Act|H\.?\s?M\.?\s+Act"),
    ("Transfer of Property Act", r"Transfer\s+of\s+Property\s+Act|T\.?\s?P\.?\s+Act"),
    ("Contract Act", r"(?:Indian\s+)?Contract\s+Act"),
]
_ACT_ALT = "|".join(f"(?P<a{i}>{pattern})" for i, (_, pattern) in enumerate(_ACTS))

_NUM = r"\d{1,4}[A-Z]{0,2}(?:\s?\(\s?\d{1,3}[A-Za-z]?\s?\))*(?:\s?\(\s?[a-z]{1,4}\s?\))?"
_SEP = r"\s*(?:,|/|&|\band\b|\bor\b|\br/w\b|\bread\s+with\b)\s*(?:[Ss]ections?\s*|[Ss]\.\s*)?"

_SECTION_RE = re.compile(
    rf"(?:\b[Ss]ections?|\bSECTIONS?|\b[Ss]ecs?\.?|\b[Ss]\.|\b[Uu]/[Ss]\.?)\s*"
    rf"(?P<nums>{_NUM}(?:{_SEP}{_NUM})*)\s*,?\s*(?:of\s+(?:the\s+)?)?(?:{_ACT_ALT})"
)
_NUM_RE = re.compile(_NUM)

_ORDER_RULE_RE = re.compile(
    r"\bOrder\s+(?P<order>[IVXLC]{1,7}|\d{1,2})\s*,?\s*Rules?\s+(?P<rule>\d{1,3}[A-Z]?)", re.IGNORECASE
)

_ARTICLE_RE = re.compile(r"\bArticles?\s+(?P<num>\d{1,3}[A-Z]?)(?P<tail>[^\n]{0,60})")
# Articles commonly invoked without naming the Constitution (writs, SLPs, fundamental rights).
_COMMON_ARTICLES = {"12", "14", "15", "19", "20", "21", "22", "32", "136", "141", "142", "226", "227", "300A", "311"}

_CITATION_PATTERNS = [
    r"\(\d{4}\)\s*\d{1,2}\s*S\.?\s?C\.?\s?C\.?\s*\d{1,4}",  # (2014) 8 SCC 273
    r"\d{4}\s*SCC\s*OnLine\s*[A-Z][A-Za-z]{1,10}\s*\d{1,6}",  # 2023 SCC OnLine SC 123
    r"AIR\s*\d{4}\s*(?:SC|[A-Z][A-Za-z]{1,8})\s*\d{1,5}",  # AIR 1973 SC 1461
    r"\[\d{4}\]\s*\d{1,2}\s*S\.?\s?C\.?\s?R\.?\s*\d{1,5}",  # [1973] Supp SCR 1 style
    r"\d{4}\s*Cri\.?\s?L\.?\s?J\.?\s*\d{1,5}",  # 2005 Cri LJ 123
    r"\d{4}\s*INSC\s*\d{1,5}",  # 2024 INSC 123 (neutral citation)
    r"\b\d{4}:[A-Z]{2,8}(?:-[A-Z]{2,4})?:\d{1,6}\b",  # 2024:DHC:1234 (HC neutral citation)
]
_CITATION_RE = re.compile("|".join(f"(?:{p})" for p in _CITATION_PATTERNS))

_TITLE_RE = re.compile(r"^(?P<line>.{3,120}?\b(?:v\.|vs\.?|versus)\s+.{3,120})$", re.IGNORECASE | re.MULTILINE)


@dataclass(frozen=True)
class StatuteRef:
    code: str
    section: str
    page: int


@dataclass(frozen=True)
class CitationRef:
    citation: str
    page: int


def _act_code(match: re.Match[str]) -> str:
    for i, (code, _) in enumerate(_ACTS):
        if match.group(f"a{i}"):
            return code
    return "Unknown"


def _clean_section(raw: str) -> str:
    return re.sub(r"\s+", "", raw)


def find_statute_refs(pages: list[str]) -> list[StatuteRef]:
    """Unique statutory references in order of first appearance."""
    seen: dict[tuple[str, str], StatuteRef] = {}

    def add(code: str, section: str, page: int) -> None:
        seen.setdefault((code, section), StatuteRef(code, section, page))

    for page_no, text in enumerate(pages, start=1):
        for match in _SECTION_RE.finditer(text):
            code = _act_code(match)
            for num in _NUM_RE.findall(match.group("nums")):
                add(code, _clean_section(num), page_no)
        for match in _ORDER_RULE_RE.finditer(text):
            add("CPC", f"Order {match.group('order').upper()} Rule {match.group('rule').upper()}", page_no)
        for match in _ARTICLE_RE.finditer(text):
            num = match.group("num")
            if "Constitution" in match.group("tail") or num in _COMMON_ARTICLES:
                add("Constitution", f"Article {num}", page_no)
    return list(seen.values())


def find_citations(pages: list[str]) -> list[CitationRef]:
    seen: dict[str, CitationRef] = {}
    for page_no, text in enumerate(pages, start=1):
        for match in _CITATION_RE.finditer(text):
            citation = re.sub(r"\s+", " ", match.group(0)).strip()
            seen.setdefault(citation, CitationRef(citation, page_no))
    return list(seen.values())


def guess_case_title(pages: list[str]) -> str | None:
    for text in pages[:2]:
        match = _TITLE_RE.search(text)
        if match:
            return re.sub(r"\s+", " ", match.group("line")).strip()
    return None
