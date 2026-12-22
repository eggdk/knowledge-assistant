"""Aggregate the 50-question / 3-scenario live evaluation for reports.

Input: evals/agent_insight/live_impact_results.json (200 retained calls)
Output: evals/formal_results/live_impact_large_summary.json
"""
from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "evals" / "agent_insight" / "live_impact_results.json"
OUTPUT = ROOT / "evals" / "formal_results" / "live_impact_large_summary.json"
SCENARIOS = ["R1", "R2", "R3"]
SCENARIO_NAMES = {
    "R1": "默认值、统计与导出规则更新",
    "R2": "权限、字段与版本分析规则更新",
    "R3": "删除模型注册文档 + 新增两项证据",
}


def wilson(successes: int, total: int) -> list[float] | None:
    """Two-sided 95% Wilson score interval for one binomial proportion."""
    if not total:
        return None
    z = 1.959963984540054
    p = successes / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total) / (1 + z * z / total)
    return [round(centre - margin, 4), round(centre + margin, 4)]


def _metrics(records: list[dict]) -> dict:
    tp = fp = fn = tn = high = 0
    review_flagged = 0
    for r in records:
        for sid in SCENARIOS:
            s = r["scenarios"][sid]
            positive = bool(s["expected_impact"])
            is_high = s["impact"]["priority"] == "high"
            high += is_high
            review_flagged += s["impact"]["priority"] != "none"
            if positive and is_high:
                tp += 1
            elif positive:
                fn += 1
            elif is_high:
                fp += 1
            else:
                tn += 1
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * tp / (2 * tp + fp + fn) if tp else None
    return {
        "pairs": len(records) * len(SCENARIOS),
        "expected_affected": tp + fn,
        "high_flagged": high,
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "true_negative": tn,
        "precision": round(precision, 4) if precision is not None else None,
        "recall": round(recall, 4) if recall is not None else None,
        "f1": round(f1, 4) if f1 is not None else None,
        "false_positive_rate": round(fp / (fp + tn), 4) if fp + tn else None,
        "high_flag_rate": round(high / (len(records) * len(SCENARIOS)), 4),
        "any_review_flagged": review_flagged,
    }


def main() -> None:
    raw = json.loads(SOURCE.read_text(encoding="utf-8"))
    records = raw["records"]
    scenarios = []
    for sid in SCENARIOS:
        tp = fp = fn = tn = 0
        for r in records:
            s = r["scenarios"][sid]
            p, h = s["expected_impact"], s["impact"]["priority"] == "high"
            tp += p and h
            fn += p and not h
            fp += not p and h
            tn += not p and not h
        high_ids = [r["id"] for r in records if r["scenarios"][sid]["impact"]["priority"] == "high"]
        new_tokens = sum(r["scenarios"][sid]["new_usage"]["total_tokens"] for r in records)
        high_new_tokens = sum(r["scenarios"][sid]["new_usage"]["total_tokens"] for r in records
                              if r["scenarios"][sid]["impact"]["priority"] == "high")
        scenarios.append({
            "id": sid, "name": SCENARIO_NAMES[sid], "questions": len(records),
            "expected_affected": tp + fn, "high_flagged": len(high_ids),
            "true_positive": tp, "false_positive": fp, "false_negative": fn, "true_negative": tn,
            "precision": round(tp / (tp + fp), 4), "recall": round(tp / (tp + fn), 4),
            "false_positive_rate": round(fp / (fp + tn), 4),
            "high_flag_rate": round(len(high_ids) / len(records), 4),
            "false_positive_ids": [r["id"] for r in records if r["scenarios"][sid]["impact"]["priority"] == "high" and not r["scenarios"][sid]["expected_impact"]],
            "high_priority_ids": high_ids,
            "new_tokens": new_tokens, "high_new_tokens": high_new_tokens,
            "new_seconds": round(sum(r["scenarios"][sid]["new_seconds"] for r in records), 2),
            "potential_new_token_saving_pct": round(100 * (1 - high_new_tokens / new_tokens), 2),
        })

    overall = {
        "pairs": 150, "expected_affected": 31, "true_positive": sum(s["true_positive"] for s in scenarios),
        "false_positive": sum(s["false_positive"] for s in scenarios),
        "false_negative": sum(s["false_negative"] for s in scenarios),
        "true_negative": sum(s["true_negative"] for s in scenarios),
        "high_flagged": sum(s["high_flagged"] for s in scenarios),
    }
    overall["precision"] = round(overall["true_positive"] / (overall["true_positive"] + overall["false_positive"]), 4)
    overall["recall"] = round(overall["true_positive"] / (overall["true_positive"] + overall["false_negative"]), 4)
    overall["f1"] = round(2 * overall["true_positive"] / (2 * overall["true_positive"] + overall["false_positive"] + overall["false_negative"]), 4)
    overall["false_positive_rate"] = round(overall["false_positive"] / (overall["false_positive"] + overall["true_negative"]), 4)
    overall["high_flag_rate"] = round(overall["high_flagged"] / 150, 4)

    old_tokens = sum(r["baseline"]["usage"]["total_tokens"] for r in records)
    new_tokens = sum(r["scenarios"][sid]["new_usage"]["total_tokens"] for r in records for sid in SCENARIOS)
    high_tokens = sum(r["scenarios"][sid]["new_usage"]["total_tokens"] for r in records for sid in SCENARIOS
                      if r["scenarios"][sid]["impact"]["priority"] == "high")
    old_seconds = sum(r["baseline"]["seconds"] for r in records)
    new_seconds = sum(r["scenarios"][sid]["new_seconds"] for r in records for sid in SCENARIOS)
    causes = Counter()
    for r in records:
        for sid in SCENARIOS:
            s = r["scenarios"][sid]
            if s["impact"]["priority"] == "high" and not s["expected_impact"]:
                reasons = set(s["impact"]["reasons"])
                if "citation_changed" in reasons:
                    causes["citation_changed"] += 1
                elif "new_evidence" in reasons:
                    causes["new_evidence_on_unanswerable"] += 1
                else:
                    causes["retrieval_rank_only"] += 1

    summary = {
        "schema_version": 1,
        "date": "2026-12-22",
        "dataset": raw["dataset"],
        "dataset_version": raw["dataset_version"],
        "model": raw["model"],
        "provider": raw["provider"],
        "source_revision": raw["source_revision"],
        "design": raw["design"],
        "questions": len(records),
        "answerable_questions": sum(r["answerable"] for r in records),
        "unanswerable_questions": sum(not r["answerable"] for r in records),
        "scenarios": scenarios,
        "overall": overall,
        "confidence_intervals_95": {
            "method": "Wilson 95% intervals; rows are paired and repeat questions across three scenarios, so intervals are approximate",
            "precision": wilson(overall["true_positive"], overall["true_positive"] + overall["false_positive"]),
            "recall": wilson(overall["true_positive"], overall["true_positive"] + overall["false_negative"]),
        },
        "false_positive_breakdown": dict(causes),
        "token_usage": {
            "baseline_50_answers": old_tokens, "all_150_new_answers": new_tokens,
            "all_150_high_priority_new_answers": high_tokens,
            "all_retained_tokens": old_tokens + new_tokens,
            "potential_new_token_saving_pct": round(100 * (1 - high_tokens / new_tokens), 2),
            "note": "按事后核对的高风险集合估算；实验为了得到全部参考，实际仍生成了全部150道新版回答，未发生真实节省。",
        },
        "timing_seconds": {
            "baseline_50": round(old_seconds, 2), "new_150": round(new_seconds, 2),
            "retained_total": round(old_seconds + new_seconds, 2),
            "note": "逐次 perf_counter，包含请求、校验与保存；非严格隔离的纯网络耗时。",
        },
        "call_accounting": {
            "retained_successful_calls": raw["successful_model_calls"],
            "successful_calls_including_discarded_reruns": raw["model_attempts"],
            "discarded_successful_calls": raw["discarded_successful_calls"],
            "note": raw["discarded_calls_note"],
        },
        "quality_audit": raw["quality_audit"],
    }
    OUTPUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", OUTPUT)
    print(json.dumps(overall, ensure_ascii=False))
    print(json.dumps(summary["token_usage"], ensure_ascii=False))
    print([(s["id"], s["expected_affected"], s["high_flagged"], s["precision"], s["recall"]) for s in scenarios])


if __name__ == "__main__":
    main()
