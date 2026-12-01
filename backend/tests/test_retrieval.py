from app.services.retrieval import chunk_document, select_chunks


def test_select_returns_everything_when_small():
    chunks = chunk_document("d1", "a.pdf", ["short page one", "short page two"])
    assert select_chunks(chunks, "anything", max_chars=10_000) == chunks


def test_bm25_picks_relevant_chunk_in_reading_order():
    filler = "\n\n".join(f"Paragraph {i} discusses procedural history and adjournments at length." for i in range(60))
    pages = [filler, "The accused was granted anticipatory bail subject to conditions.", filler]
    chunks = chunk_document("d1", "a.pdf", pages, target_chars=300)
    picked = select_chunks(chunks, "anticipatory bail conditions", max_chars=400)
    assert any("anticipatory bail" in c.text for c in picked)
    assert [c.order for c in picked] == sorted(c.order for c in picked)
