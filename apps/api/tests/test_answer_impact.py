"""Verify impact detection and preview through the real HTTP endpoints."""

import pytest
from fastapi.testclient import TestClient

from app.answer_generation import GeneratedAnswer
from app.answer_impact import impact_priority, substantive_new_evidence_indices
from app.answer_records import save_answer
from app.answer_revalidations import knowledge_revision, load_impact_summary
from app.config import get_database_path
from app.knowledge_store import import_document
from app.main import app


def test_rank_drift_of_existing_material_is_not_high_but_new_document_is():
    question = "导出的 Trace Bundle 会自动设置什么加密密码？"
    previous = [{"relative_path": "view-traces.md", "heading": "导出", "content": "导出设置说明。"}]
    current = [
        {"relative_path": "view-traces.md", "heading": "导出", "content": "导出时按筛选范围导出，不涉及加密设置。"},
        {"relative_path": "view-traces.md", "heading": "导出", "content": "导出设置说明。"},
    ]
    assert substantive_new_evidence_indices(question, previous, current) == set()
    old_style_high = impact_priority(["retrieval_changed"], [], previous, current)
    assert old_style_high == "high"  # the former rank-only promotion
    assert impact_priority(["retrieval_changed"], [], previous, current,
                           substantive_new_indices=set()) == "medium"
    # A document introduced after the saved answer is substantive even when it
    # reuses the old wording, so genuine new conflicts still get urgent review.
    assert substantive_new_evidence_indices(
        question, previous, current, new_document_paths={"view-traces.md"},
    ) == {0}


@pytest.fixture
def client(tmp_path, monkeypatch):
    database = tmp_path / "impact.sqlite3"
    app.dependency_overrides[get_database_path] = lambda: database
    monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)
    try:
        with TestClient(app) as http:
            yield http, database
    finally:
        app.dependency_overrides.clear()


def test_change_inspection_and_replay(client, monkeypatch):
    http, database = client
    kb = http.post("/api/knowledge-bases", json={"name": "变更测试"}).json()["id"]
    base = f"/api/knowledge-bases/{kb}"
    calls = []

    def generate(question, hits, *, history, topic):
        calls.append((question, topic))
        if not hits:
            return GeneratedAnswer("资料不足", "insufficient_evidence", [], [])
        return GeneratedAnswer(hits[0].chunk.content, "generated", hits[:1], ["S1"], {"total_tokens": 20})

    monkeypatch.setattr("app.api_routes.generate_answer", generate)

    def upload(name, content):
        result = http.post(base + "/documents/import", files={"files": (name, content.encode("utf-8"))})
        assert result.status_code == 200 and result.json()["failed"] == 0

    original = "# 分页规则\n每页显示20条记录。"
    upload("view-traces.md", original + "\n\n# 备注\n苹果。")
    answer = http.post(base + "/answers", json={"question": "分页规则", "page_context": "trace"}).json()
    answer_id = answer["answer_id"]
    absent = http.post(base + "/answers", json={"question": "量子火车"}).json()
    absent_id = absent["answer_id"]
    legacy_id = save_answer(database, kb, "分页规则", [], {**answer, "answer_id": None})

    def impact():
        response = http.get(base + "/answer-impact")
        assert response.status_code == 200
        return {item["record"]["answer_id"]: item for item in response.json()}

    before = impact()
    assert before[answer_id]["status"] == "same_evidence"
    assert before[answer_id]["priority"] == "none"
    assert before[legacy_id]["status"] == "unknown"
    assert before[legacy_id]["priority"] == "unknown"
    assert before[absent_id]["status"] == "same_evidence"

    # Reordering sections and editing unrelated content preserves the cited fact.
    upload("view-traces.md", "# 备注\n香蕉。\n\n" + original)
    moved = impact()[answer_id]
    assert moved["status"] == "same_evidence" and moved["citation_changes"] == []

    # New evidence can affect an already answered question even when the
    # original citation remains intact.
    upload("new-pagination.md", "# 分页规则\n另一个页面每页显示30条记录。")
    added = impact()[answer_id]
    assert added["status"] == "needs_review"
    assert added["reasons"] == ["retrieval_changed"] and added["citation_changes"] == []
    added_document = next(doc for doc in http.get(base + "/documents").json() if doc["relative_path"] == "new-pagination.md")
    assert http.delete(base + f"/documents/{added_document['id']}").status_code == 204

    upload("view-traces.md", original.replace("20", "50"))
    upload("new.md", "# 量子火车\n量子火车使用特殊轨道。")
    cached = load_impact_summary(database, kb, knowledge_revision(database, kb), 3)
    assert cached is not None, "document import schedules an automatic scan"
    after = impact()
    assert after[answer_id]["status"] == "needs_review"
    assert after[answer_id]["priority"] == "high"
    assert "citation_changed" in after[answer_id]["reasons"]
    assert after[answer_id]["citation_changes"][0]["current_version"] == 3
    assert "new_evidence" in after[absent_id]["reasons"]
    assert after[absent_id]["priority"] == "high"
    assert after[legacy_id]["status"] == "needs_review"
    assert len(calls) == 2, "inspection must be retrieval-only"
    summary = http.get(base + "/answer-impact/summary").json()
    assert summary["total"] == 3 and summary["counts"]["high"] == 3
    assert summary["scanned_at"] == cached[1]
    assert summary["current_review_counts"]["not_reviewed"] == 3

    replay = http.post(base + f"/answers/{answer_id}/revalidate")
    assert replay.status_code == 200
    body = replay.json()
    assert "20条" in body["old_response"]["answer"] and "50条" in body["new_response"]["answer"]
    assert body["new_response"]["answer_id"] is None
    assert body["page_context"] == "trace" and body["context_available"] is True
    assert body["usage"]["total_tokens"] == 20
    assert body["review_status"] == "pending" and body["is_current"] is True
    assert len(http.get(base + "/answer-records").json()) == 3
    history_url = base + f"/answers/{answer_id}/revalidations"
    assert http.get(history_url).json() == [body]
    assert impact()[answer_id]["latest_revalidation"]["review_id"] == body["review_id"]

    review_url = history_url + f"/{body['review_id']}/review"
    decision = {"decision": "approved", "comment": "已核对 V3 原文"}
    approved = http.put(review_url, json=decision)
    assert approved.status_code == 200
    assert approved.json()["review_status"] == "approved"
    assert approved.json()["reviewed_at"] is not None
    assert http.put(review_url, json=decision).json() == approved.json()
    assert http.put(review_url, json={"decision": "rejected"}).status_code == 409
    assert impact()[answer_id]["latest_revalidation"]["review_status"] == "approved"
    refreshed = http.get(base + "/answer-impact/summary").json()
    assert refreshed["scanned_at"] == summary["scanned_at"]
    assert refreshed["current_review_counts"]["approved"] == 1

    second = http.post(base + f"/answers/{answer_id}/revalidate").json()
    assert second["review_id"] != body["review_id"]
    assert len(http.get(history_url).json()) == 2
    second_url = history_url + f"/{second['review_id']}/review"

    document = next(doc for doc in http.get(base + "/documents").json() if doc["relative_path"] == "view-traces.md")
    assert http.delete(base + f"/documents/{document['id']}").status_code == 204
    removed = impact()[answer_id]
    assert removed["citation_changes"][0]["reason"] == "document_removed"
    assert removed["citation_changes"][0]["current_version"] is None
    assert removed["latest_revalidation"]["is_current"] is False
    assert http.put(second_url, json=decision).status_code == 409
    assert all(not item["is_current"] for item in http.get(history_url).json())
    assert http.put(review_url, json=decision).json()["review_status"] == "approved"

    # The original record stays intact while a new revision gets a fresh review.
    third = http.post(base + f"/answers/{answer_id}/revalidate").json()
    rejected = http.put(history_url + f"/{third['review_id']}/review", json={"decision": "rejected", "comment": "待补资料"})
    assert rejected.status_code == 200 and rejected.json()["review_status"] == "rejected"
    assert len(http.get(base + "/answer-records").json()) == 3
    other_kb = http.post("/api/knowledge-bases", json={"name": "另一个库"}).json()["id"]
    assert http.get(f"/api/knowledge-bases/{other_kb}/answer-impact").json() == []
    assert http.post(f"/api/knowledge-bases/{other_kb}/answers/{answer_id}/revalidate").status_code == 404
    assert http.get(f"/api/knowledge-bases/{other_kb}/answers/{answer_id}/revalidations").status_code == 404
    assert http.put(f"/api/knowledge-bases/{other_kb}/answers/{answer_id}/revalidations/{third['review_id']}/review", json=decision).status_code == 404
    assert http.put(base + f"/answers/{absent_id}/revalidations/{third['review_id']}/review", json=decision).status_code == 404
    assert http.get(base + "/answer-impact?limit=1&offset=0").status_code == 200

    batch_url = base + "/answer-revalidations/batch"
    before_calls = len(calls)
    payload = {"answer_ids": [answer_id, absent_id, "missing"]}
    batch = http.post(batch_url, json=payload)
    assert batch.status_code == 200
    assert [item["status"] for item in batch.json()["items"]] == ["generated", "generated", "failed"]
    assert batch.json()["items"][2]["error_code"] == 404
    # Rejected prior record gives a new attempt, missing remains an isolated error.
    assert len(calls) == before_calls + 2
    retry = http.post(batch_url, json=payload).json()
    assert [item["status"] for item in retry["items"]] == ["reused", "reused", "failed"]
    assert retry["usage"] == {} and len(calls) == before_calls + 2
    assert http.post(batch_url, json={"answer_ids": [answer_id, answer_id]}).status_code == 422
    assert http.get(base + "/answer-impact/summary").json()["current_review_counts"]["pending"] == 2


def test_concurrent_knowledge_edit_does_not_save_stale_replay(client, monkeypatch):
    http, database = client
    kb = http.post("/api/knowledge-bases", json={"name": "并发测试"}).json()["id"]
    base = f"/api/knowledge-bases/{kb}"
    import_document(database, kb, "guide.md", b"# Trace\nTrace version one", retain_original=False)

    def generate(question, hits, *, history, topic):
        return GeneratedAnswer(hits[0].chunk.content, "generated", hits[:1], ["S1"])

    monkeypatch.setattr("app.api_routes.generate_answer", generate)
    answer = http.post(base + "/answers", json={"question": "Trace"}).json()
    answer_id = answer["answer_id"]

    def generate_while_editing(question, hits, *, history, topic):
        import_document(database, kb, "guide.md", b"# Trace\nTrace version two", retain_original=False)
        return generate(question, hits, history=history, topic=topic)

    monkeypatch.setattr("app.api_routes.generate_answer", generate_while_editing)
    replay = http.post(base + f"/answers/{answer_id}/revalidate")
    assert replay.status_code == 409
    assert http.get(base + f"/answers/{answer_id}/revalidations").json() == []
    assert http.get(base + "/answer-records").json()[0]["response"] == answer
