"""Old criminal law -> new criminal law lookups (IPC->BNS, CrPC->BNSS, IEA->BSA).

Answers come only from the curated table in data/law_mappings.json, never from the AI:
a wrong section number in a filing is worse than "not found".
"""

import json
import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

from app.services.legal_parser import StatuteRef

_DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "law_mappings.json"

OLD_CODES = ("IPC", "CrPC", "IEA")


@dataclass(frozen=True)
class LawMapping:
    old_code: str
    old_section: str
    new_code: str
    new_section: str | None
    subject: str
    note: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class _Table:
    acts: dict[str, dict[str, str]]
    by_section: dict[tuple[str, str], LawMapping]


def normalise_section(section: str) -> str:
    return re.sub(r"\s+", "", section).upper()


@lru_cache
def _table() -> _Table:
    raw = json.loads(_DATA_FILE.read_text(encoding="utf-8"))
    by_section: dict[tuple[str, str], LawMapping] = {}
    for code, rows in raw["mappings"].items():
        new_code = raw["acts"][code]["new_code"]
        for row in rows:
            mapping = LawMapping(code, row["old"], new_code, row["new"], row["subject"], row.get("note"))
            by_section[(code, normalise_section(row["old"]))] = mapping
    return _Table(acts=raw["acts"], by_section=by_section)


def acts() -> dict[str, dict[str, str]]:
    return _table().acts


def lookup(code: str, section: str) -> LawMapping | None:
    """Exact match first (e.g. 156(3)), then the base section (e.g. 302(1) -> 302)."""
    table = _table().by_section
    key = normalise_section(section)
    if (code, key) in table:
        return table[(code, key)]
    base = re.match(r"\d+[A-Z]*", key)
    return table.get((code, base.group(0))) if base else None


def search(query: str, limit: int = 25) -> list[LawMapping]:
    q = query.strip().lower()
    if not q:
        return []
    results = [
        m
        for m in _table().by_section.values()
        if q in m.subject.lower() or q == m.old_section.lower() or q == (m.new_section or "").lower()
    ]
    return results[:limit]


def map_references(refs: list[StatuteRef]) -> list[dict]:
    """For each old-law reference found in a document, return its new-law equivalent (if known)."""
    out = []
    for ref in refs:
        if ref.code not in OLD_CODES:
            continue
        mapping = lookup(ref.code, ref.section)
        out.append(
            {
                "old_code": ref.code,
                "old_section": ref.section,
                "page": ref.page,
                "mapping": mapping.to_dict() if mapping else None,
            }
        )
    return out
