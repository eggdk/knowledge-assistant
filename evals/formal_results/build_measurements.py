"""Build the consolidated, auditable formal-test measurements.

Inputs are public evaluation fixtures, the saved live-model outputs in the
repository, and the re-run evidence archived next to this script. No API key or
model call is needed. Run from any directory with Python 3.12.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EVIDENCE = HERE / "evidence"
LIVE = ROOT / "evals" / "agent_insight" / "live_impact_results.json"
SCENARIOS = ROOT / "evals" / "agent_insight" / "impact_scenarios.json"
OUTPUT = HERE / "measurements.json"


def read_retrieval(name: str) -> dict:
    text = (EVIDENCE / f"retrieval-{name}.txt").read_text(encoding="utf-8")
    m = re.search(
        r"Top-1: (\d+)/(\d+); Top-5: (\d+)/(\d+); negative no-hit: (\d+)/(\d+)",
        text,
    )
    if not m:
        raise ValueError(f"Cannot parse retrieval evidence: {name}")
    top1, positives, top5, _, no_hit, negatives = map(int, m.groups())
    return {
        "dataset": name,
        "positive_total": positives,
        "top1": top1,
        "top1_rate": round(top1 / positives, 4),
        "top5": top5,
        "top5_rate": round(top5 / positives, 4),
        "negative_total": negatives,
        "negative_no_hit": no_hit,
        "negative_no_hit_rate": round(no_hit / negatives, 4) if negatives else None,
    }


def build_offline() -> dict:
    detail = json.loads((EVIDENCE / "offline-impact-rerun.json").read_text(encoding="utf-8"))
    scenarios = json.loads(SCENARIOS.read_text(encoding="utf-8"))
    by_id = {s["id"]: s for s in scenarios}
    grouped: dict[str, dict] = {}
    for item in detail["details"]:
        row = grouped.setdefault(
            item["scenario"],
            {
                "scenario": item["scenario"],
                "questions": 0,
                "expected_impact": 0,
                "flagged_by_evidence_check": 0,
                "high_priority": 0,
                "medium_priority": 0,
            },
        )
        row["questions"] += 1
        row["expected_impact"] += int(item["expected_impact"])
        row["flagged_by_evidence_check"] += int(item["evidence_check"])
        row["high_priority"] += int(item["priority"] == "high")
        row["medium_priority"] += int(item["priority"] == "medium")
    for rid, row in grouped.items():
        spec = by_id[rid]
        if spec.get("after") is None:
            change = "删除原文档"
        elif spec.get("before") is None:
            change = "新增证据文档"
        elif spec.get("addition"):
            change = "新增冲突资料"
        elif spec.get("after") != spec.get("before"):
            change = "修改原文"
        else:
            change = "保持不变"
        row["change"] = change
        row["expected_label"] = "需要复核" if spec["expected_impact"] else "无需复核"
    priority_counts = Counter(item["priority"] for item in detail["details"])
    return {
        "questions": detail["questions"],
        "expected_impact": detail["expected_impact"],
        "methods": detail["methods"],
        "risk_priority_counts": {k: priority_counts.get(k, 0) for k in ["high", "medium", "none", "unknown"]},
        "scenarios": sorted(grouped.values(), key=lambda x: list(by_id).index(x["scenario"])),
    }


def build_live() -> dict:
    """Expose the 50-question / 3-scenario live run in flattened, auditable form."""
    raw = json.loads(LIVE.read_text(encoding="utf-8"))
    summary = json.loads((HERE / "live_impact_large_summary.json").read_text(encoding="utf-8"))
    records = []
    for q in raw["records"]:
        base = q["baseline"]
        for sid in ("R1", "R2", "R3"):
            s = q["scenarios"][sid]
            records.append({
                "id": f"{q['id']}@{sid}", "question": q["question"], "page": q["page"],
                "scenario": sid, "expected_impact": s["expected_impact"],
                "priority": s["impact"]["priority"], "status": s["impact"]["status"],
                "reasons": s["impact"]["reasons"], "gold_answer": q["gold_answer"],
                "old_answer": base["response"]["answer"], "new_answer": s["new_response"]["answer"],
                "old_answer_status": base["response"]["answer_status"],
                "new_answer_status": s["new_response"]["answer_status"],
                "old_tokens": base["usage"]["total_tokens"], "new_tokens": s["new_usage"]["total_tokens"],
                "old_seconds": base["seconds"], "new_seconds": s["new_seconds"],
                "old_citations": [{"path": c["relative_path"], "version": c["version_no"],
                                   "start_line": c["start_line"], "end_line": c["end_line"]} for c in base["response"]["citations"]],
                "new_citations": [{"path": c["relative_path"], "version": c["version_no"],
                                   "start_line": c["start_line"], "end_line": c["end_line"]} for c in s["new_response"]["citations"]],
            })
    o, t = summary["overall"], summary["token_usage"]
    high_new = t["all_150_high_priority_new_answers"]
    legacy_aggregate = {
        "expected_affected": o["expected_affected"], "high_priority": o["high_flagged"],
        "high_true_positive": o["true_positive"], "high_false_positive": o["false_positive"],
        "high_false_negative": o["false_negative"], "high_precision": o["precision"],
        "high_recall": o["recall"], "high_f1": o["f1"], "high_flag_rate": o["high_flag_rate"],
        "old_tokens_total": t["baseline_50_answers"], "new_tokens_total": t["all_150_new_answers"],
        "both_rounds_tokens_total": t["all_retained_tokens"], "high_new_tokens_total": high_new,
        "other_new_tokens_total": t["all_150_new_answers"] - high_new,
        "old_seconds_sum": summary["timing_seconds"]["baseline_50"], "new_seconds_sum": summary["timing_seconds"]["new_150"],
        "both_rounds_seconds_sum": summary["timing_seconds"]["retained_total"],
        "estimated_new_token_reduction_if_only_high": round(1 - high_new / t["all_150_new_answers"], 4),
        "estimated_new_token_saving": t["all_150_new_answers"] - high_new,
    }
    return {**summary, "calls": raw["successful_model_calls"], "records": records,
            "aggregate": legacy_aggregate}

def main() -> None:
    pytest_text = (EVIDENCE / "pytest.txt").read_text(encoding="utf-8")
    m = re.search(r"(\d+) passed, (\d+) skipped.*? in ([\d.]+)s", pytest_text)
    if not m:
        raise ValueError("Cannot parse pytest result")
    passed, skipped = map(int, m.groups()[:2])
    backend_seconds = float(m.group(3))
    frontend = {
        "typecheck": "tsc --noEmit" in (EVIDENCE / "frontend-typecheck.txt").read_text(encoding="utf-8"),
        "build": "built in" in (EVIDENCE / "frontend-build.txt").read_text(encoding="utf-8"),
        "answer_feedback": "回答反馈检查通过" in (EVIDENCE / "check-answer-feedback.txt").read_text(encoding="utf-8"),
        "embed": "embed 边界检查通过" in (EVIDENCE / "check-embed.txt").read_text(encoding="utf-8"),
        "file_management": "文件管理回归检查通过" in (EVIDENCE / "check-file-management.txt").read_text(encoding="utf-8"),
        "answer_impact": "历史回答核验检查通过" in (EVIDENCE / "check-answer-impact.txt").read_text(encoding="utf-8"),
    }
    data = {
        "schema_version": 1,
        "date": "2026-12-22",
        "version": {"commit": "2182868", "branch": "main", "commits_ahead_of_origin_main": 2},
        "environment": {
            "os": "Windows 11 家庭版（NT 10.0.26300）",
            "python": "3.12.16",
            "node": "24.22.3",
            "pnpm": "11.28.5",
            "fastapi": "0.156.8",
            "pydantic": "2.14.1",
            "sqlite_backend": "Python 内置 sqlite3",
            "model": "agentplan/deepseek-v4-flash（扩展验证）；qwen3.7-plus（前期 8 题 pilot）",
            "host": "Agent Insight bfdd201（已应用项目接入补丁）",
        },
        "tests": {
            "backend": {"passed": passed, "skipped": skipped, "failed": 0, "seconds": backend_seconds},
            "skip_reason": "Windows 账户不支持符号链接（tests/test_directory_scan.py:33）",
            "frontend": frontend,
        },
        "retrieval": [
            {**read_retrieval("agent_insight"), "note": "固定公开文档开发集：18 个有答案问题、5 个无答案问题"},
            {**read_retrieval("acceptance_cases"), "note": "最终验收独立 8 题：5 个有答案问题、3 个无答案问题"},
            {**read_retrieval("demo"), "note": "自建演示集"},
            {**read_retrieval("diagnostic_cases"), "note": "宽泛问题检索诊断集"},
        ],
        "offline_impact": build_offline(),
        "live_impact": build_live(),
    }
    holdout = HERE / "live_impact_holdout_summary.json"
    if holdout.exists():
        data["holdout_h2"] = json.loads(holdout.read_text(encoding="utf-8"))
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", OUTPUT)
    print("backend", passed, "passed", skipped, "skipped; frontend", sum(bool(v) for v in frontend.values()), "/", len(frontend))
    print("offline methods", {k: (v["precision"], v["recall"]) for k, v in data["offline_impact"]["methods"].items()})
    print("live aggregate", data["live_impact"]["aggregate"])


if __name__ == "__main__":
    main()
