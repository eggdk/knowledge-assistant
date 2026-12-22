"""Independent H2 holdout live evaluation (100 questions x 4 new scenarios).

The design uses the same in-repo generation / citation-validation / impact
pipeline as the application.  A baseline knowledge base is created once and
snapshotted; each scenario runs against its own copy of that baseline.

Run from apps/api with the repository virtualenv:

    python -m app.live_impact_large_evaluation --live --model <model-id> \
        --dataset ../../evals/agent_insight/live_impact_large_dataset.json \
        --output ../../storage/formal-test/live-large/raw_results.json

The API key is read from DASHSCOPE_API_KEY; it is never written to the report.
`--insecure-tls` is only for a trusted internal OpenAI-compatible gateway.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
DOCS = ROOT / "evals" / "agent_insight" / "docs"
DEFAULT_DATASET = ROOT / "evals" / "agent_insight" / "live_impact_holdout_dataset.json"
DEFAULT_OUTPUT = ROOT / "storage" / "formal-test" / "live-holdout" / "raw_results.json"
KB_NAME = "Knowledge Assistant independent holdout H2"


def _write_json(path: Path, value: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _configure(model: str, insecure_tls: bool) -> None:
    """Set the model on the app modules (do not change production defaults)."""
    import httpx
    import app.answer_generation as generation
    import app.api_routes as routes

    generation.MODEL_NAME = model
    routes.MODEL_NAME = model
    if insecure_tls:
        original_post = httpx.post

        def post(*args, **kwargs):
            kwargs["verify"] = False
            kwargs["timeout"] = max(float(kwargs.get("timeout", 30.0)), 120.0)
            return original_post(*args, **kwargs)

        httpx.post = post


def _source_texts() -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(DOCS.glob("*.md"))}


def _upload(db: Path, kb_id: str, path: str, content: str) -> None:
    from app.knowledge_store import import_document

    import_document(db, kb_id, path, content.encode("utf-8"), retain_original=False)


def _copy_sqlite(src: Path, dst: Path) -> None:
    if dst.exists():
        dst.unlink()
    with sqlite3.connect(src) as source, sqlite3.connect(dst) as target:
        source.backup(target)


def _apply_scenario(db: Path, kb_id: str, scenario: dict, baseline_docs: dict[str, str]) -> None:
    """Apply one scenario to the copied baseline knowledge base."""
    from app.knowledge_store import delete_document, list_document_records

    documents = dict(baseline_docs)
    replacements: dict[str, str] = {}
    for edit in scenario.get("replacements", []):
        path = edit["path"]
        before, after = edit["before"], edit["after"]
        text = documents[path]
        count = text.count(before)
        expected = edit.get("count", 1)
        if count != expected:
            raise ValueError(f"{scenario['id']} replacement count {count} != {expected}: {before[:60]!r}")
        documents[path] = text.replace(before, after)
        replacements[path] = documents[path]

    for name in scenario.get("deletions", []):
        record = next((d for d in list_document_records(db, kb_id) if d.relative_path == name), None)
        if record is None:
            raise ValueError(f"Missing document to delete: {name}")
        delete_document(db, kb_id, record.document_id)

    for path, content in replacements.items():
        _upload(db, kb_id, path, content)
    for addition in scenario.get("additions", []):
        _upload(db, kb_id, addition["path"], addition["content"])


def _call_with_retry(fn, *, retries: int, report: dict, label: str):
    """Retry transient provider/validation failures while leaving an audit trail."""
    last_exc = None
    for attempt in range(1, retries + 1):
        report["model_attempts"] += 1
        try:
            return fn()
        except Exception as exc:  # ModelAnswerError / timeout / transient gateway error
            last_exc = exc
            report.setdefault("retry_log", []).append(
                {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "label": label,
                 "attempt": attempt, "error": f"{type(exc).__name__}: {exc}"[:500]}
            )
            print(f"  retry {label} attempt {attempt}: {type(exc).__name__}: {exc}"[:300], flush=True)
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"{label} failed after {retries} attempts: {last_exc}")


def _compact_response(view: dict) -> dict:
    """Keep answers plus citation identity/lines/heading, not full source payloads."""
    citations = []
    for c in view.get("citations") or []:
        citations.append({
            "label": c.get("label"), "relative_path": c.get("relative_path"),
            "version_no": c.get("version_no"), "start_line": c.get("start_line"),
            "end_line": c.get("end_line"), "heading": c.get("heading"),
            "content_sha256": __import__("hashlib").sha256((c.get("content") or "").encode("utf-8")).hexdigest()[:16],
        })
    return {"answer_status": view.get("answer_status"), "answer": view.get("answer"),
            "model": view.get("model"), "citations": citations}


def _baseline(dataset: dict, report: dict, state_dir: Path, retries: int) -> None:
    from app.answer_generation import generate_answer
    from app.answer_impact import evidence_snapshot
    from app.answer_records import save_answer
    from app.api_routes import _generated_view
    from app.knowledge_store import create_knowledge_base
    from app.page_context import retrieve_for_page

    db = state_dir / "baseline.sqlite3"
    if db.exists() and report.get("kb_id_baseline") and any(r.get("baseline") for r in report["records"]):
        # Resume an interrupted baseline without changing answer IDs.
        kb_id = report["kb_id_baseline"]
    else:
        if db.exists():
            db.unlink()
        kb_id = create_knowledge_base(db, KB_NAME)
        report["kb_id_baseline"] = kb_id
        texts = _source_texts()
        for name, content in texts.items():
            _upload(db, kb_id, name, content)
        report["baseline_docs"] = sorted(texts)
        report["baseline_db"] = str(db)
    _write_json(Path(report["_output"]), {k: v for k, v in report.items() if not k.startswith("_")})

    for q in dataset["questions"]:
        rec = q["_record"]
        if rec.get("baseline") is not None:
            continue
        hits, topic, clarify = retrieve_for_page(db, kb_id, q["question"], q["question"], q["page"], 5)
        rec["baseline_retrieval"] = {
            "hits": len(hits), "topic": topic, "clarify": clarify,
            "sources": [{"path": h.chunk.relative_path, "version": h.chunk.version_no,
                         "start_line": h.chunk.start_line, "end_line": h.chunk.end_line,
                         "heading": h.chunk.heading, "score": round(h.score, 4)} for h in hits],
        }
        if clarify:
            raise RuntimeError(f"Unexpected clarification for {q['id']} at baseline")
        started = time.perf_counter()
        answer = _call_with_retry(lambda: generate_answer(q["question"], hits, topic=topic),
                                  retries=retries, report=report, label=f"{q['id']} baseline")
        elapsed = round(time.perf_counter() - started, 3)
        view = _generated_view(q["question"], answer, bool(hits))
        answer_id = save_answer(
            db, kb_id, q["question"], [], view.model_dump(exclude={"answer_id"}),
            retrieval_snapshot={"page_context": q["page"], "limit": 5, "topic": topic,
                                "matches": evidence_snapshot(hits)},
        )
        rec["baseline"] = {"answer_id": answer_id, "response": _compact_response(view.model_dump()),
                           "usage": answer.usage, "seconds": elapsed}
        report["successful_model_calls"] += 1
        report["baseline_completed"] = sum(1 for r in dataset["questions"] if r["_record"].get("baseline") is not None)
        _write_json(Path(report["_output"]), report)
        print(f"{q['id']} baseline {view.answer_status} {answer.usage}", flush=True)


def _impact_map(db: Path, kb_id: str) -> dict:
    from app.api_routes import inspect_answer_impact

    items, offset = [], 0
    while True:
        page = inspect_answer_impact(kb_id, db, limit=20, offset=offset)
        items.extend(page)
        if len(page) < 20:
            break
        offset += len(page)
    return {str(item.record.answer_id): item for item in items}


def _scenarios(dataset: dict, report: dict, state_dir: Path, retries: int) -> None:
    from app.api_routes import BatchRevalidationRequest, batch_revalidate_answers

    baseline_db = state_dir / "baseline.sqlite3"
    kb_id = report["kb_id_baseline"]
    baseline_texts = _source_texts()
    for scenario in dataset.get("scenarios", []):
        sid = scenario["id"]
        if all(sid in (q["_record"].get("scenarios") or {})
               and "new_response" in q["_record"]["scenarios"][sid]
               for q in dataset["questions"]):
            continue
        db = state_dir / f"scenario-{sid}.sqlite3"
        has_cells = any(sid in (q["_record"].get("scenarios") or {}) for q in dataset["questions"])
        if has_cells and db.exists():
            # Preserve paid work if a run stopped mid-scenario: the isolated DB
            # and per-question cells are written together after every call.
            report.setdefault("resumed_partial_scenarios", []).append(sid)
        else:
            _copy_sqlite(baseline_db, db)
            _apply_scenario(db, kb_id, scenario, baseline_texts)
        impacts = _impact_map(db, kb_id)
        print(f"scenario {sid}: impact map {len(impacts)} records", flush=True)
        for q in dataset["questions"]:
            rec = q["_record"]
            impact = impacts[str(rec["baseline"]["answer_id"])]
            previous_cell = (rec.get("scenarios") or {}).get(sid) or {}
            rec.setdefault("scenarios", {})[sid] = {
                "expected_impact": q["id"] in scenario["affected_ids"],
                "impact": {"status": impact.status, "priority": impact.priority,
                           "reasons": list(impact.reasons),
                           "citation_changes": [{"reason": c.reason, "path": c.relative_path,
                                                 "old_version": c.old_version,
                                                 "current_version": c.current_version}
                                                for c in getattr(impact, "citation_changes", [])]},
                **{k: previous_cell[k] for k in ("new_response", "new_usage", "new_seconds") if k in previous_cell},
            }
            _write_json(Path(report["_output"]), report)

        for q in dataset["questions"]:
            rec = q["_record"]
            cell = rec["scenarios"][sid]
            if "new_response" in cell:
                continue
            answer_id = rec["baseline"]["answer_id"]
            started = time.perf_counter()
            item = None
            for attempt in range(1, retries + 1):
                report["model_attempts"] += 1
                started = time.perf_counter()
                response = batch_revalidate_answers(kb_id, BatchRevalidationRequest(answer_ids=[answer_id]), db)
                elapsed = round(time.perf_counter() - started, 3)
                item = response.items[0]
                if item.result is not None:
                    break
                report.setdefault("retry_log", []).append(
                    {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "label": f"{q['id']} {sid}",
                     "attempt": attempt, "error": f"HTTP {item.error_code} {item.error}"[:500]}
                )
                print(f"  retry {q['id']} {sid} attempt {attempt}: HTTP {item.error_code} {item.error}"[:300], flush=True)
                if attempt < retries:
                    time.sleep(2 * attempt)
            if item is None or item.result is None:
                raise RuntimeError(f"{q['id']} {sid} replay failed after {retries} attempts: HTTP {item.error_code} {item.error}")
            new_view = item.result.new_response.model_dump()
            cell["new_response"] = _compact_response(new_view)
            cell["new_usage"] = item.result.usage
            cell["new_seconds"] = elapsed
            report["successful_model_calls"] += 1
            report["scenario_completed"] = sum(
                1 for r in dataset["questions"] if sid in (r["_record"].get("scenarios") or {})
                and "new_response" in r["_record"]["scenarios"][sid]
            )
            _write_json(Path(report["_output"]), report)
            print(f"{q['id']} {sid} {new_view.get('answer_status')} {item.result.usage}", flush=True)
        report.setdefault("scenarios_complete", []).append(sid)
        _write_json(Path(report["_output"]), report)


def main() -> int:
    parser = argparse.ArgumentParser(description="Independent H2 holdout live impact evaluation (100 questions x 4 scenarios)")
    parser.add_argument("--live", action="store_true", help="Explicitly allow paid model calls")
    parser.add_argument("--model", default="agentplan/deepseek-v4-flash")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--stage", choices=["all", "baseline", "scenarios"], default="all")
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--insecure-tls", action="store_true", help="Only for the trusted internal gateway")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if not args.live:
        parser.error("Use --live to explicitly enable paid model requests for this holdout dataset")
    if not os.environ.get("DASHSCOPE_API_KEY"):
        parser.error("DASHSCOPE_API_KEY is not configured in this process")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.dataset = args.dataset.resolve(); args.output = args.output.resolve()
    state_dir = args.output.parent
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    report = None
    if args.resume and args.output.exists():
        report = json.loads(args.output.read_text(encoding="utf-8"))
    if report is None:
        report = {
            "schema_version": 2, "dataset": dataset["name"], "dataset_version": dataset["version"],
            "dataset_path": str(args.dataset.relative_to(ROOT)).replace("\\", "/"),
            "design": "50 questions, one baseline + three independent simulated revisions",
            "model": args.model, "provider": "user-provided OpenAI-compatible gateway",
            "source_revision": dataset["source_revision"], "started_at": datetime.now(timezone.utc).isoformat(),
            "successful_model_calls": 0, "model_attempts": 0,
            "records": [], "scenarios_complete": [],
        }
        for q in dataset["questions"]:
            rec = {k: v for k, v in q.items() if k not in ("_record",)}
            rec["baseline"] = None
            rec["scenarios"] = {}
            q["_record"] = rec
            report["records"].append(rec)
    else:
        by_id = {r["id"]: r for r in report["records"]}
        for q in dataset["questions"]:
            q["_record"] = by_id[q["id"]]
    report["_output"] = str(args.output)
    report["model"] = args.model
    report["seed"] = dataset.get("seed")
    report["requested_scenarios"] = [s["id"] for s in dataset.get("scenarios", [])]

    _configure(args.model, args.insecure_tls)
    _write_json(args.output, {k: v for k, v in report.items() if not k.startswith("_")})
    if args.stage in ("all", "baseline"):
        _baseline(dataset, report, state_dir, args.retries)
    if args.stage in ("all", "scenarios"):
        _scenarios(dataset, report, state_dir, args.retries)
    report["completed_at"] = datetime.now(timezone.utc).isoformat()
    report["required_model_calls"] = len(dataset["questions"]) * (1 + len(dataset.get("scenarios", [])))
    _write_json(args.output, {k: v for k, v in report.items() if not k.startswith("_")})
    print(f"Report: {args.output}; successful calls {report['successful_model_calls']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
