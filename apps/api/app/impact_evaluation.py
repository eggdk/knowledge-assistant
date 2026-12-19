"""Reproduce a synthetic knowledge-update impact experiment without model calls."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from app.answer_impact import evidence_snapshot
from app.answer_records import save_answer
from app.api_routes import _source_match, inspect_answer_impact
from app.knowledge_store import create_knowledge_base, delete_document, import_document, list_document_records
from app.page_context import retrieve_for_page


SCENARIOS = Path(__file__).resolve().parents[3] / "evals" / "agent_insight" / "impact_scenarios.json"


def _summarize(expected: set[str], predicted: set[str], all_ids: set[str]) -> dict:
    true_positive = len(expected & predicted)
    return {
        "review_count": len(predicted), "true_positive": true_positive,
        "false_positive": len(predicted - expected), "false_negative": len(expected - predicted),
        "precision": round(true_positive / len(predicted), 4) if predicted else None,
        "recall": round(true_positive / len(expected), 4) if expected else None,
        "potential_generation_reduction": round(1 - len(predicted) / len(all_ids), 4),
    }


def evaluate() -> dict:
    scenarios = json.loads(SCENARIOS.read_text(encoding="utf-8"))
    with TemporaryDirectory(prefix="impact-eval-") as temporary:
        database = Path(temporary) / "impact.sqlite3"
        kb_id = create_knowledge_base(database, "Synthetic impact evaluation")

        def upload(path, content):
            import_document(database, kb_id, path, content.encode("utf-8"), retain_original=False)

        for scenario in scenarios:
            if scenario["before"] is not None:
                upload(scenario["path"], scenario["before"])

        # Stub answers with manually specified old facts, but use actual retrieval
        # and cite only a retrieved chunk from the known source document.
        labels = {}
        for scenario in scenarios:
            for question in scenario["questions"]:
                page = scenario.get("page_context")
                hits, topic, clarify = retrieve_for_page(database, kb_id, question, question, page, 5)
                if clarify:
                    raise ValueError(f"Unexpected clarification for {question}")
                old_answer = scenario["old_answer"]
                citations = []
                if old_answer is not None:
                    fact = scenario["before"].splitlines()[1]
                    source = next(((i, hit) for i, hit in enumerate(hits, 1)
                                   if hit.chunk.relative_path == scenario["path"] and fact in hit.chunk.content), None)
                    if source is None:
                        raise ValueError(f"Original evidence not in Top-5: {question}")
                    index, hit = source
                    citations = [{**_source_match(hit).model_dump(), "label": f"S{index}"}]
                answer_id = save_answer(
                    database, kb_id, question, [],
                    {"question": question, "answer": old_answer or "资料不足",
                     "answer_status": "generated" if old_answer else "insufficient_evidence",
                     "model": None, "citations": citations},
                    retrieval_snapshot={"page_context": page, "limit": 5, "topic": topic,
                                        "matches": evidence_snapshot(hits)},
                )
                labels[answer_id] = scenario

        old_documents = {doc.relative_path: doc for doc in list_document_records(database, kb_id)}
        for scenario in scenarios:
            if scenario["after"] is None:
                delete_document(database, kb_id, old_documents[scenario["path"]].document_id)
            elif scenario["after"] != scenario["before"]:
                upload(scenario["path"], scenario["after"])
            if addition := scenario.get("addition"):
                upload(addition["path"], addition["content"])
        current_documents = {doc.relative_path: doc for doc in list_document_records(database, kb_id)}

        records = []
        for offset in range(0, len(labels), 20):
            records.extend(inspect_answer_impact(kb_id, database, limit=20, offset=offset))
        if len(records) != len(labels):
            raise RuntimeError("Not all synthetic records were evaluated")

        expected = {answer_id for answer_id, label in labels.items() if label["expected_impact"]}
        file_baseline, proposed, high_priority, details = set(), set(), set(), []
        for item in records:
            answer_id = item.record.answer_id
            scenario = labels[answer_id]
            if any(current_documents.get(citation.relative_path) != old_documents.get(citation.relative_path)
                   for citation in item.record.response.citations):
                file_baseline.add(answer_id)
            if item.status == "needs_review":
                proposed.add(answer_id)
            if item.priority == "high":
                high_priority.add(answer_id)
            details.append({"scenario": scenario["id"], "question": item.record.question,
                            "expected_impact": scenario["expected_impact"], "file_version": answer_id in file_baseline,
                            "evidence_check": answer_id in proposed, "priority": item.priority, "reasons": item.reasons})
        all_ids = set(labels)
        return {
            "dataset": "synthetic Agent Insight-like scenarios", "questions": len(labels),
            "expected_impact": len(expected), "methods": {
                "full_review": _summarize(expected, all_ids, all_ids),
                "file_version": _summarize(expected, file_baseline, all_ids),
                "evidence_check": _summarize(expected, proposed, all_ids),
                "high_priority_only": _summarize(expected, high_priority, all_ids),
            }, "details": details,
        }


if __name__ == "__main__":
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
