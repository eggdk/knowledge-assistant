"""Re-run only the local impact detector on retained live-evaluation records.

This makes it possible to evaluate a detector-only change (for example the
substantive-new-evidence rule) without paying for model calls again.  The raw
answers, citations, token usage and elapsed times are left untouched.  The
model-call accounting (200 retained / 350 attempted) also stays unchanged.

Usage (repo root):
    python evals/formal_results/reclassify_live_large.py \
        --raw storage/formal-test/live-large/raw_results.json \
        --scenario-dir storage/formal-test/live-large

The previous results remain in git history and, locally, in the *before_tuning*
backups made before this command was run.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.api_routes import inspect_answer_impact  # noqa: E402

SCENARIOS = ["R1", "R2", "R3"]


def _classify(db: Path, kb: str) -> dict:
    items, offset = [], 0
    while True:
        page = inspect_answer_impact(kb, db, limit=20, offset=offset)
        items.extend(page)
        if len(page) < 20:
            break
        offset += len(page)
    return {str(item.record.answer_id): item for item in items}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=ROOT / "storage/formal-test/live-large/raw_results.json")
    ap.add_argument("--scenario-dir", type=Path, default=ROOT / "storage/formal-test/live-large")
    ap.add_argument("--results", type=Path, default=ROOT / "evals/agent_insight/live_impact_results.json")
    ap.add_argument("--summary", type=Path, default=ROOT / "evals/formal_results/live_impact_large_summary.json")
    args = ap.parse_args()
    raw = json.loads(args.raw.read_text(encoding="utf-8"))
    kb = raw["kb_id_baseline"]
    old_counts = Counter()
    for sid in SCENARIOS:
        impacts = _classify(args.scenario_dir / f"scenario-{sid}.sqlite3", kb)
        assert len(impacts) == len(raw["records"])
        for rec in raw["records"]:
            cell = rec["scenarios"][sid]
            before = cell["impact"]
            if before["priority"] == "high":
                old_counts[(sid, "TP" if cell["expected_impact"] else "FP")] += 1
            impact = impacts[str(rec["baseline"]["answer_id"])]
            cell["impact"] = {
                "status": impact.status,
                "priority": impact.priority,
                "reasons": list(impact.reasons),
                "citation_changes": [
                    {"reason": c.reason, "path": c.relative_path,
                     "old_version": c.old_version, "current_version": c.current_version}
                    for c in getattr(impact, "citation_changes", [])
                ],
            }
    raw["detector_revision"] = "substantive-new-evidence-v2"
    raw["reclassified_note"] = (
        "Local post-hoc detector reclassification; no model call repeated. "
        "All answers, citations and usage are the retained 200-call run. "
        "This is a same-dataset error-analysis iteration, not an independent holdout."
    )
    args.raw.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # The compact, committed results keep every response and usage field but
    # omit baseline retrieval candidates (they remain in the local raw file).
    old = json.loads(args.results.read_text(encoding="utf-8"))
    records = [{k: v for k, v in rec.items() if k != "baseline_retrieval"} for rec in raw["records"]]
    compact = {
        key: raw[key] for key in (
            "schema_version", "dataset", "dataset_version", "dataset_path", "design",
            "model", "provider", "source_revision", "started_at", "completed_at",
            "successful_model_calls", "model_attempts", "discarded_successful_calls",
            "discarded_calls_note", "detector_revision", "reclassified_note",
        ) if key in raw
    }
    compact.update({
        "scenario_ids": raw["requested_scenarios"],
        "dataset_question_count": len(records),
        "pair_count": len(records) * len(SCENARIOS),
        "records": records,
        "quality_audit": old["quality_audit"],
    })
    args.results.write_text(json.dumps(compact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "evals/formal_results/analyze_live_large.py")], check=True)
    summary = json.loads(args.summary.read_text(encoding="utf-8"))
    for key in ("overall", "scenarios", "token_usage", "timing_seconds",
                "confidence_intervals_95", "false_positive_breakdown", "call_accounting",
                "questions", "answerable_questions", "unanswerable_questions"):
        compact[key] = summary[key]
    compact["scenario_count"] = len(summary["scenarios"])
    args.results.write_text(json.dumps(compact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("detector:", raw["detector_revision"])
    print("old high counts:", dict(old_counts))
    print("new overall:", json.dumps(summary["overall"], ensure_ascii=False))
    print("new breakdown:", summary["false_positive_breakdown"])


if __name__ == "__main__":
    main()
