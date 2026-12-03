"""Direct knowledge entries must use the same retrieval and version lifecycle."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.config import get_database_path
from app.knowledge_store import delete_document, import_document
from app.main import app


@pytest.fixture
def client(tmp_path):
    app.dependency_overrides[get_database_path] = lambda: tmp_path / "qa.sqlite3"
    try:
        with TestClient(app) as http:
            yield http
    finally:
        app.dependency_overrides.clear()


def test_qa_pair_create_search_edit_delete_and_isolation(client):
    kb_id = client.post("/api/knowledge-bases", json={"name": "测试"}).json()["id"]
    base = f"/api/knowledge-bases/{kb_id}"
    entry = {"question": " 巡检周期是多久？ ", "answer": " 十九天 "}
    response = client.post(base + "/qa-pairs", json=entry)
    assert response.status_code == 201
    created = response.json()
    assert created["status"] == "created" and created["searchable"]
    document_id = created["document_id"]
    entry_url = base + "/qa-pairs/" + document_id
    detail_url = base + "/documents/" + document_id
    detail = client.get(detail_url).json()
    assert detail["content"] == "问题：\n巡检周期是多久？\n\n回答：\n十九天\n"
    assert client.put(entry_url, json=entry).json()["status"] == "unchanged"
    entry["answer"] = "二十八天"
    changed = client.put(entry_url, json=entry).json()
    assert changed["status"] == "updated" and changed["version_no"] == 2
    hits = client.post(base + "/questions", json={"question": "巡检周期"}).json()["matches"]
    assert "二十八天" in hits[0]["content"] and hits[0]["relative_path"] == created["relative_path"]
    assert "十九天" in client.get(detail_url + "?version_no=1").json()["content"]
    other = client.post("/api/knowledge-bases", json={"name": "别的库"}).json()["id"]
    assert client.put(f"/api/knowledge-bases/{other}/qa-pairs/{document_id}", json=entry).status_code == 404
    assert client.delete(detail_url).status_code == 204
    assert client.put(entry_url, json=entry).status_code == 404
    assert client.post(base + "/questions", json={"question": "巡检周期"}).json()["matches"] == []


def test_qa_pair_rejects_blank_fields_and_editing_uploaded_documents(client):
    kb_id = client.post("/api/knowledge-bases", json={"name": "测试"}).json()["id"]
    base = f"/api/knowledge-bases/{kb_id}"
    for body in ({"question": " ", "answer": "A"}, {"question": "Q", "answer": "\n"}):
        assert client.post(base + "/qa-pairs", json=body).status_code == 422
    client.post(base + "/documents/import", files={"files": ("guide.txt", b"guide")})
    document_id = client.get(base + "/documents").json()[0]["id"]
    assert client.put(base + "/qa-pairs/" + document_id, json={"question": "Q", "answer": "A"}).status_code == 422
    assert client.post("/api/knowledge-bases/missing/qa-pairs", json={"question": "Q", "answer": "A"}).status_code == 404


def test_edit_does_not_restore_entry_deleted_during_request(client, monkeypatch):
    kb_id = client.post("/api/knowledge-bases", json={"name": "测试"}).json()["id"]
    base = f"/api/knowledge-bases/{kb_id}"
    entry = client.post(base + "/qa-pairs", json={"question": "Q", "answer": "A"}).json()
    from app import api_routes

    read_document = api_routes._require_document

    def read_then_delete(database_path, selected_kb, document_id, version_no=None):
        result = read_document(database_path, selected_kb, document_id, version_no)
        delete_document(database_path, selected_kb, document_id)
        return result

    monkeypatch.setattr(api_routes, "_require_document", read_then_delete)
    response = client.put(base + "/qa-pairs/" + entry["document_id"], json={"question": "Q", "answer": "B"})
    assert response.status_code == 404
    assert client.get(base + "/documents").json() == []


def test_structured_qa_read_preserves_multiline_fields_and_history(client):
    kb_id = client.post("/api/knowledge-bases", json={"name": "测试"}).json()["id"]
    base = f"/api/knowledge-bases/{kb_id}"
    entry = {"question": "解释这个标记\n\n回答：\n的作用", "answer": "多行答案\n\n回答：\n也是正文"}
    created = client.post(base + "/qa-pairs", json=entry).json()
    url = base + "/qa-pairs/" + created["document_id"]
    detail = client.get(url)
    assert detail.status_code == 200
    assert detail.json()["question"] == entry["question"]
    assert detail.json()["answer"] == entry["answer"]
    changed = {**entry, "answer": "新的答案", "expected_version_no": 1}
    assert client.put(url, json=changed).json()["version_no"] == 2
    assert client.get(url + "?version_no=1").json()["answer"] == entry["answer"]
    assert client.get(url).json()["answer"] == "新的答案"
    assert client.get(url + "?version_no=0").status_code == 422
    assert client.get(url + "?version_no=3").status_code == 404
    other = client.post("/api/knowledge-bases", json={"name": "另一个库"}).json()["id"]
    assert client.get(f"/api/knowledge-bases/{other}/qa-pairs/{created['document_id']}").status_code == 404
    client.delete(base + "/documents/" + created["document_id"])
    assert client.get(url).status_code == 404


def test_old_text_entries_remain_readable_and_backfill_on_unchanged_save(client):
    database = app.dependency_overrides[get_database_path]()
    kb_id = client.post("/api/knowledge-bases", json={"name": "旧资料"}).json()["id"]
    result = import_document(database, kb_id, "qa/legacy.txt", "问题：\nQ\n\n回答：\nA\n".encode(), retain_original=True)
    url = f"/api/knowledge-bases/{kb_id}/qa-pairs/{result.document_id}"
    assert client.get(url).json()["question"] == "Q"
    assert client.get(url).json()["answer"] == "A"
    response = client.put(url, json={"question": "Q", "answer": "A", "expected_version_no": 1})
    assert response.json()["status"] == "unchanged"
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT question, answer FROM qa_pair_versions").fetchall() == [("Q", "A")]
    ambiguous = import_document(database, kb_id, "qa/ambiguous.txt", "问题：\nQ\n\n回答：\nA\n\n回答：\nB\n".encode(), retain_original=True)
    assert client.get(f"/api/knowledge-bases/{kb_id}/qa-pairs/{ambiguous.document_id}").status_code == 409
    assert client.get(f"/api/knowledge-bases/{kb_id}/documents/{ambiguous.document_id}").status_code == 200


def test_stale_concurrent_editor_cannot_overwrite_newer_answer(client):
    kb_id = client.post("/api/knowledge-bases", json={"name": "并发编辑"}).json()["id"]
    created = client.post(f"/api/knowledge-bases/{kb_id}/qa-pairs", json={"question": "Q", "answer": "A"}).json()
    url = f"/api/knowledge-bases/{kb_id}/qa-pairs/{created['document_id']}"

    def edit(answer):
        return client.put(url, json={"question": "Q", "answer": answer, "expected_version_no": 1})

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(edit, ["B", "C"]))
    assert sorted(response.status_code for response in responses) == [200, 409]
    conflict = next(response for response in responses if response.status_code == 409)
    assert conflict.json()["detail"]["current_version_no"] == 2
    assert client.get(url).json()["version_no"] == 2
    assert client.put(url, json={"question": "Q", "answer": "D", "expected_version_no": 0}).status_code == 422


def test_identical_text_with_different_field_boundaries_creates_new_version(client):
    kb_id = client.post("/api/knowledge-bases", json={"name": "字段边界"}).json()["id"]
    first = {"question": "Q", "answer": "A\n\n回答：\nB"}
    created = client.post(f"/api/knowledge-bases/{kb_id}/qa-pairs", json=first).json()
    url = f"/api/knowledge-bases/{kb_id}/qa-pairs/{created['document_id']}"
    second = {"question": "Q\n\n回答：\nA", "answer": "B", "expected_version_no": 1}
    assert client.put(url, json=second).json()["version_no"] == 2
    assert client.get(url).json()["question"] == second["question"]
    assert client.get(url + "?version_no=1").json()["question"] == first["question"]


def test_structured_fields_and_text_roll_back_together_on_failed_edit(client, monkeypatch):
    from app import knowledge_store

    kb_id = client.post("/api/knowledge-bases", json={"name": "事务测试"}).json()["id"]
    created = client.post(f"/api/knowledge-bases/{kb_id}/qa-pairs", json={"question": "Q", "answer": "A"}).json()
    url = f"/api/knowledge-bases/{kb_id}/qa-pairs/{created['document_id']}"

    def fail_metadata(*args):
        raise sqlite3.IntegrityError("injected write failure")

    monkeypatch.setattr(knowledge_store, "_insert_qa_fields", fail_metadata)
    with pytest.raises(sqlite3.IntegrityError):
        client.put(url, json={"question": "Q", "answer": "B", "expected_version_no": 1})
    assert client.get(url).json()["answer"] == "A"
    assert client.get(url).json()["version_no"] == 1
    assert client.get(url + "?version_no=2").status_code == 404
