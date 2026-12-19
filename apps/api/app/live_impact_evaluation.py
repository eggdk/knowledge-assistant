"""Opt-in 8-question live evaluation on pinned public docs and simulated revisions."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import uuid4

from app.answer_generation import MODEL_NAME, generate_answer, require_model_key
from app.answer_impact import evidence_snapshot
from app.answer_records import save_answer
from app.api_routes import (_generated_view, inspect_answer_impact, batch_revalidate_answers,
                            BatchRevalidationRequest)
from app.knowledge_store import create_knowledge_base, delete_document, import_document, list_document_records
from app.page_context import retrieve_for_page


ROOT = Path(__file__).resolve().parents[3]
PUBLIC_DOCS = ROOT / "evals" / "agent_insight" / "docs"
CASES = [
    {"id": "L01", "question": "Trace 列表每页展示几条数据？", "page": "trace", "expected_impact": True,
     "before": "20 条", "after": "50 条", "source_after": "view-traces.md"},
    {"id": "L02", "question": "实验中每个 Case 的 Agent 执行上限默认是多少分钟？", "page": "experiments", "expected_impact": True,
     "before": "10 分钟", "after": "15 分钟", "source_after": "experiments.md"},
    {"id": "L03", "question": "模型注册中的连接测试超时默认值与范围分别是多少？", "page": "general", "expected_impact": True,
     "before": "60 秒；10～300 秒", "after": None, "source_after": None},
    {"id": "L04", "question": "实验结束后会通过短信通知我吗？需要启用什么设置？", "page": "experiments", "expected_impact": True,
     "before": None, "after": "启用短信订阅后会通知；默认关闭", "source_after": "notification-demo.md"},
    {"id": "L05", "question": "链路追踪同时选择两个用户标签时，两个标签都需满足吗？", "page": "trace", "expected_impact": False,
     "before": "都需满足，AND", "after": "都需满足，AND", "source_after": "view-traces.md"},
    {"id": "L06", "question": "实验导入 JSON 配置支持的文件大小和嵌套层数上限是多少？", "page": "experiments", "expected_impact": False,
     "before": "256 KiB、32 层", "after": "256 KiB、32 层", "source_after": "experiments.md"},
    {"id": "L07", "question": "从 Trace 重复向评测数据集添加样例时，按什么字段去重？", "page": "general", "expected_impact": False,
     "before": "taskId", "after": "taskId", "source_after": "datasets.md"},
    {"id": "L08", "question": "创建评测数据集时，先定义评测集还是先填数据项？", "page": "general", "expected_impact": False,
     "before": "先定义评测集，再维护数据项", "after": "先定义评测集，再维护数据项", "source_after": "datasets.md"},
]


def _replace_once(content: str, before: str, after: str) -> str:
    if content.count(before) != 1:
        raise ValueError(f"Expected uniquely located source text: {before}")
    return content.replace(before, after, 1)


def evaluate_live(report: Path) -> dict:
    require_model_key()
    records = []
    result = {"dataset": "pinned Agent Insight public documentation with simulated changes", "model": MODEL_NAME,
              "max_question_generations": len(CASES) * 2, "records": records}

    def save_report():
        report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    with TemporaryDirectory(prefix="live-impact-") as temporary:
        database = Path(temporary) / "evaluation.sqlite3"
        kb_id = create_knowledge_base(database, "Public documents live impact test")
        documents = {path.name: path.read_text(encoding="utf-8") for path in PUBLIC_DOCS.glob("*.md")}

        def upload(path: str, content: str):
            import_document(database, kb_id, path, content.encode("utf-8"), retain_original=False)

        for path, content in sorted(documents.items()):
            upload(path, content)
        for case in CASES:
            hits, topic, clarify = retrieve_for_page(database, kb_id, case["question"], case["question"], case["page"], 5)
            if clarify:
                raise ValueError(f"Unexpected clarification: {case['id']}")
            started = perf_counter()
            answer = generate_answer(case["question"], hits, topic=topic)
            view = _generated_view(case["question"], answer, bool(hits))
            answer_id = save_answer(database, kb_id, case["question"], [], view.model_dump(exclude={"answer_id"}),
                                    retrieval_snapshot={"page_context": case["page"], "limit": 5,
                                                        "topic": topic, "matches": evidence_snapshot(hits)})
            records.append({**case, "answer_id": answer_id, "old_answer": view.model_dump(), "old_usage": answer.usage,
                            "old_seconds": round(perf_counter() - started, 3)})
            save_report()
            print(f"{case['id']} baseline: {answer.status} ({answer.usage or {}})", flush=True)

        upload("view-traces.md", _replace_once(documents["view-traces.md"], "列表每页显示 20 条", "列表每页显示 50 条"))
        upload("experiments.md", _replace_once(documents["experiments.md"], "每个 Case 的 Agent 执行上限默认是 10 分钟", "每个 Case 的 Agent 执行上限默认是 15 分钟"))
        registry = next(doc for doc in list_document_records(database, kb_id) if doc.relative_path == "model-registry.md")
        delete_document(database, kb_id, registry.document_id)
        upload("datasets.md", documents["datasets.md"] + "\n\n## 文档维护备注\n本次只修订说明文档的排版。\n")
        upload("notification-demo.md", "# 实验结束短信通知（模拟版本）\n实验结束后会向启用了短信订阅的用户发送短信通知。短信订阅默认关闭，需要在通知设置中启用。")

        impacts = {item.record.answer_id: item for item in inspect_answer_impact(kb_id, database, limit=20, offset=0)}
        for record in records:
            impact = impacts[record["answer_id"]]
            record["impact"] = {"status": impact.status, "priority": impact.priority, "reasons": impact.reasons}
            save_report()

        # Generate for all eight as a small full-review reference, including
        # questions that the proposed method would have deferred.
        for record in records:
            started = perf_counter()
            response = batch_revalidate_answers(kb_id, BatchRevalidationRequest(answer_ids=[record["answer_id"]]), database)
            item = response.items[0]
            record["new_seconds"] = round(perf_counter() - started, 3)
            if item.result is None:
                record["error"] = item.error
                save_report()
                raise RuntimeError(f"{record['id']} replay failed: HTTP {item.error_code}")
            record["new_answer"] = item.result.new_response.model_dump()
            record["new_usage"] = item.result.usage
            save_report()
            print(f"{record['id']} replay: {item.result.new_response.answer_status} ({item.result.usage or {}})", flush=True)
        result["complete"] = True
        save_report()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Controlled paid-provider evaluation (up to 16 question generations)")
    parser.add_argument("--live", action="store_true", help="Enable real model requests using the environment key")
    parser.add_argument("--output", type=Path, default=ROOT / "storage" / f"live-impact-{uuid4().hex[:8]}.json")
    args = parser.parse_args()
    if not args.live:
        parser.error("Use --live to explicitly enable up to 16 model requests")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    evaluate_live(args.output)
    print(f"Report: {args.output}")
