"""Aggregate the 50-question / 3-scenario live evaluation for reports.

Input: evals/agent_insight/live_impact_holdout_results.json (100 baseline + 400 new retained calls)
Output: evals/formal_results/live_impact_large_summary.json
"""
from __future__ import annotations

import json
import math
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "evals" / "agent_insight" / "live_impact_holdout_results.json"
OUTPUT = ROOT / "evals" / "formal_results" / "live_impact_holdout_summary.json"
SCENARIOS = ["R4", "R5", "R6", "R7"]
SCENARIO_NAMES = {
    "R4": "上线范围、自动加入与供应商选择更新",
    "R5": "Goal Plus 展示、Pi 目录缓存、观点抽取与模型面板更新",
    "R6": "Bundle 导入、Benchmark 终态、数据集分页与连接测试更新",
    "R7": "协作事件幂等、OpenCode 重试、数据集字段与模型命名更新",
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


def cluster_bootstrap(records: list[dict], scenarios: list[str], *, resamples: int = 20000, seed: int = 42) -> dict:
    """Resample whole questions, keeping each question's four scenarios together."""
    rng = random.Random(seed)
    precisions: list[float] = []
    recalls: list[float] = []
    false_positive_counts: list[int] = []
    for _ in range(resamples):
        sample = [rng.choice(records) for _ in records]
        tp = fp = fn = 0
        for rec in sample:
            for sid in scenarios:
                cell = rec["scenarios"][sid]
                high = cell["impact"]["priority"] == "high"
                expected = bool(cell["expected_impact"])
                tp += expected and high
                fp += (not expected) and high
                fn += expected and not high
        precisions.append(tp / (tp + fp) if tp + fp else 0.0)
        recalls.append(tp / (tp + fn) if tp + fn else 0.0)
        false_positive_counts.append(fp)
    precisions.sort(); recalls.sort(); false_positive_counts.sort()
    lo, hi = int(0.025 * resamples), int(0.975 * resamples) - 1
    return {
        "method": "percentile bootstrap over 100 questions (resampling each question's 4 scenarios together); not a correction for single-label annotation",
        "resamples": resamples, "seed": seed,
        "precision": [round(precisions[lo], 4), round(precisions[hi], 4)],
        "recall": [round(recalls[lo], 4), round(recalls[hi], 4)],
        "false_positive_count": [false_positive_counts[lo], false_positive_counts[hi]],
    }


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
        "pairs": len(records) * len(SCENARIOS),
        "expected_affected": sum(s["expected_affected"] for s in scenarios),
        "true_positive": sum(s["true_positive"] for s in scenarios),
        "false_positive": sum(s["false_positive"] for s in scenarios),
        "false_negative": sum(s["false_negative"] for s in scenarios),
        "true_negative": sum(s["true_negative"] for s in scenarios),
        "high_flagged": sum(s["high_flagged"] for s in scenarios),
    }
    overall["precision"] = round(overall["true_positive"] / (overall["true_positive"] + overall["false_positive"]), 4)
    overall["recall"] = round(overall["true_positive"] / (overall["true_positive"] + overall["false_negative"]), 4)
    overall["f1"] = round(2 * overall["true_positive"] / (2 * overall["true_positive"] + overall["false_positive"] + overall["false_negative"]), 4)
    overall["false_positive_rate"] = round(overall["false_positive"] / (overall["false_positive"] + overall["true_negative"]), 4)
    overall["high_flag_rate"] = round(overall["high_flagged"] / (len(records) * len(SCENARIOS)), 4)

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
        "schema_version": 2,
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
            "method": "Wilson 95% intervals; rows are paired and repeat each question across four holdout scenarios, so intervals are approximate",
            "precision": wilson(overall["true_positive"], overall["true_positive"] + overall["false_positive"]),
            "recall": wilson(overall["true_positive"], overall["true_positive"] + overall["false_negative"]),
        },
        "cluster_bootstrap_95": cluster_bootstrap(records, SCENARIOS),
        "false_positive_breakdown": dict(causes),
        "token_usage": {
            "baseline_100_answers": old_tokens, "all_400_new_answers": new_tokens,
            "all_400_high_priority_new_answers": high_tokens,
            "all_retained_tokens": old_tokens + new_tokens,
            "potential_new_token_saving_pct": round(100 * (1 - high_tokens / new_tokens), 2),
            "note": "按冻结检测器在留出集上给出的高风险集合估算；为保证完整参考实际生成全部400道新版回答，未发生实际节省。",
        },
        "timing_seconds": {
            "baseline_100": round(old_seconds, 2), "new_400": round(new_seconds, 2),
            "retained_total": round(old_seconds + new_seconds, 2),
            "note": "逐次 perf_counter，包含请求、校验与保存；非严格隔离的纯网络耗时。H2留出集，规则未在看完结果后再调整。",
        },
        "call_accounting": {
            "retained_successful_calls": raw["successful_model_calls"],
            "successful_calls_including_discarded_reruns": raw["model_attempts"],
            "discarded_successful_calls": raw.get("discarded_successful_calls", 0),
            "note": raw.get("discarded_calls_note", "无整批弃用重跑。"),
        },
        "quality_audit": raw.get("quality_audit", {}),
    }
    OUTPUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", OUTPUT)
    print(json.dumps(overall, ensure_ascii=False))
    print(json.dumps(summary["token_usage"], ensure_ascii=False))
    print([(s["id"], s["expected_affected"], s["high_flagged"], s["precision"], s["recall"]) for s in scenarios])


if __name__ == "__main__":
    main()
