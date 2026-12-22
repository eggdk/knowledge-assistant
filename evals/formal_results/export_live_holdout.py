"""Export the raw H2 holdout run to a compact, reviewable results file.

No model call is made. baseline_retrieval candidate contents stay in the local
ignored raw file; every answer, citation, usage, time, prediction and retry log
is retained here. Run after the live holdout and after adding quality_audit to
the raw report if manual review has been completed.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "storage/formal-test/live-holdout/raw_results.json"
OUT = ROOT / "evals/agent_insight/live_impact_holdout_results.json"


def main() -> None:
    raw = json.loads(RAW.read_text(encoding="utf-8"))
    records = [{k: v for k, v in rec.items() if k != "baseline_retrieval"} for rec in raw["records"]]
    compact = {
        "schema_version": 2,
        "evaluation_phase": raw.get("evaluation_phase", "independent_holdout_h2"),
        "dataset": raw["dataset"], "dataset_version": raw["dataset_version"],
        "dataset_path": raw.get("dataset_path", "evals/agent_insight/live_impact_holdout_dataset.json"),
        "dataset_sha256": raw.get("dataset_sha256", ""), "design": raw.get("design", ""),
        "model": raw["model"], "provider": raw["provider"], "source_revision": raw["source_revision"],
        "started_at": raw["started_at"], "completed_at": raw.get("completed_at", ""),
        "successful_model_calls": raw["successful_model_calls"], "model_attempts": raw["model_attempts"],
        "discarded_successful_calls": raw.get("discarded_successful_calls", 0),
        "required_model_calls": raw.get("required_model_calls", 500),
        "scenario_ids": raw["requested_scenarios"], "dataset_question_count": len(records),
        "answerable_questions": sum(bool(r["answerable"]) for r in records),
        "unanswerable_questions": sum(not r["answerable"] for r in records),
        "scenario_count": len(raw["requested_scenarios"]),
        "records": records, "retry_log": raw.get("retry_log", []),
        "metadata_correction_after_baseline": raw.get("metadata_correction_after_baseline", ""),
        "quality_audit": raw.get("quality_audit", {}),
    }
    summary_path = ROOT / "evals/formal_results/live_impact_holdout_summary.json"
    if summary_path.exists():
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        for key in ("overall", "scenarios", "token_usage", "timing_seconds", "call_accounting",
                    "confidence_intervals_95", "cluster_bootstrap_95", "false_positive_breakdown"):
            if key in summary:
                compact[key] = summary[key]
    OUT.write_text(json.dumps(compact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", OUT, OUT.stat().st_size, "bytes; records", len(records))


if __name__ == "__main__":
    main()
