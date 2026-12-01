from app.services import law_mapping
from app.services.legal_parser import find_citations, find_statute_refs, guess_case_title


def refs(text: str) -> set[tuple[str, str]]:
    return {(r.code, r.section) for r in find_statute_refs([text])}


def test_sections_with_acts_and_read_with():
    found = refs("registered under Sections 420, 406 and 120B IPC read with Section 34 of the Indian Penal Code")
    assert {("IPC", "420"), ("IPC", "406"), ("IPC", "120B"), ("IPC", "34")} <= found


def test_procedure_and_evidence_codes():
    found = refs("Petition u/s 438 Cr.P.C. for anticipatory bail. Certificate under Section 65B of the Evidence Act.")
    assert ("CrPC", "438") in found
    assert ("IEA", "65B") in found


def test_new_codes_and_subsections():
    found = refs("charged under Section 103(1) BNS and Section 482 of the BNSS")
    assert ("BNS", "103(1)") in found
    assert ("BNSS", "482") in found


def test_civil_order_rule_and_articles():
    found = refs("application under Order XXXIX Rule 1 and 2 CPC; writ under Article 226 of the Constitution")
    assert ("CPC", "Order XXXIX Rule 1") in found
    assert ("Constitution", "Article 226") in found


def test_article_in_contract_is_not_constitution():
    assert refs("as provided in Article 5 of this Agreement") == set()


def test_citations():
    found = {c.citation for c in find_citations(["See (2014) 8 SCC 273, AIR 1973 SC 1461 and 2024 INSC 512."])}
    assert found == {"(2014) 8 SCC 273", "AIR 1973 SC 1461", "2024 INSC 512"}


def test_case_title():
    assert (
        guess_case_title(["HIGH COURT\nArnesh Kumar v. State of Bihar\nJUDGMENT"]) == "Arnesh Kumar v. State of Bihar"
    )


def test_law_mapping_lookups():
    assert law_mapping.lookup("IPC", "302").new_section == "103(1)"
    assert law_mapping.lookup("IPC", "498A").new_section == "85"
    assert law_mapping.lookup("CrPC", "438").new_section == "482"
    assert law_mapping.lookup("CrPC", "156(3)").new_section == "175(3)"
    assert law_mapping.lookup("CrPC", "156(1)").new_section == "175"  # falls back to base section
    assert law_mapping.lookup("IEA", "65B").new_section == "63"
    omitted = law_mapping.lookup("IPC", "377")
    assert omitted is not None and omitted.new_section is None
    assert law_mapping.lookup("IPC", "9999") is None


def test_law_search():
    assert any(m.old_section == "302" for m in law_mapping.search("murder"))
