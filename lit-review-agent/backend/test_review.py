"""Run with: python test_review.py   (offline; uses fictional sample abstracts)"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import orchestrator  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from app import app  # noqa: E402
from subagents import CritiqueSubagent, SearchSubagent  # noqa: E402
from corpus import CORPUS  # noqa: E402

RAG = "retrieval augmented generation evaluation"


def test_search_ranks_relevant_sources_and_skips_unrelated():
    ids = [d["id"] for d in SearchSubagent().search(RAG)]
    assert ids and ids[0] in {"DOC-02", "DOC-01", "DOC-03", "DOC-04", "DOC-07"}, ids
    assert "DOC-06" not in ids  # soil moisture paper


def test_critique_flags_small_sample_and_missing_limitations():
    doc = next(d for d in CORPUS if d["id"] == "DOC-03")
    flags = CritiqueSubagent().review(doc)
    assert any("small sample" in f for f in flags) and any("limitations noted" in f for f in flags), flags
    doc2 = next(d for d in CORPUS if d["id"] == "DOC-02")
    assert "no limitations stated" in CritiqueSubagent().review(doc2)


def test_start_stops_at_source_review_and_writes_nothing():
    run = orchestrator.start(RAG)
    assert run["status"] == "awaiting_source_review", run
    assert run["draft"] is None and run["included"] == []


def test_excluded_source_is_not_cited_and_every_claim_has_a_citation():
    run = orchestrator.start(RAG)
    drop = run["candidates"][0]["id"]
    done = orchestrator.confirm_sources(run, "asha", [drop])
    assert done["status"] == "draft_ready", done
    assert drop not in done["included"]
    assert f"[{drop}]" not in done["draft"]
    body = done["draft"].split("## Findings")[1].split("## Sources included")[0]
    claim_lines = [l for l in body.splitlines() if l.startswith("- ")]
    assert claim_lines and all(re.search(r"\[DOC-\d\d\]$", l) for l in claim_lines), claim_lines
    assert "fictional sample abstracts" in done["draft"]


def test_cannot_confirm_twice_or_with_unknown_ids():
    run = orchestrator.start(RAG)
    try:
        orchestrator.confirm_sources(run, "asha", ["DOC-99"])
    except ValueError as exc:
        assert "unknown source" in str(exc)
    else:
        raise AssertionError("unknown id should be refused")
    done = orchestrator.confirm_sources(run, "asha")
    try:
        orchestrator.confirm_sources(done, "asha")
    except ValueError as exc:
        assert "not waiting" in str(exc)
    else:
        raise AssertionError("second confirm should be refused")


def test_all_excluded_and_no_match_are_clear_outcomes():
    run = orchestrator.start(RAG)
    all_ids = [d["id"] for d in run["candidates"]]
    assert orchestrator.confirm_sources(run, "asha", all_ids)["status"] == "completed"
    none = orchestrator.start("quantum violin concertos")
    assert none["status"] == "completed" and "No sample" in none["reason"]


def test_empty_topic_is_an_error():
    assert orchestrator.start("   ")["status"] == "error"


def test_api_flow():
    with TestClient(app) as c:
        run = c.post("/reviews", json={"topic": RAG}).json()
        assert run["status"] == "awaiting_source_review"
        assert c.post(f"/reviews/{run['id']}/confirm-sources", json={"reviewer": "", "exclude": []}).status_code == 422
        done = c.post(f"/reviews/{run['id']}/confirm-sources", json={"reviewer": "asha", "exclude": []}).json()
        assert done["status"] == "draft_ready"
        assert c.post(f"/reviews/{run['id']}/confirm-sources", json={"reviewer": "asha", "exclude": []}).status_code == 409
        assert c.get(f"/reviews/{run['id']}").json()["status"] == "draft_ready"
        assert c.get("/").status_code == 200


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"{len(tests)} tests passed")
