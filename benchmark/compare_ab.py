"""Compare Prompt A (MCP) and Prompt B (vanilla) against ground truth."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


ROOT = Path("benchmark")
GROUND_TRUTH = ROOT / "ground_truth.json"
MCP_RESULTS = ROOT / "results_mcp" / "full_run_mcp.json"
VANILLA_RESULTS = ROOT / "results_vanilla" / "full_run_vanilla.json"
OUTPUT_JSON = ROOT / "comparison_metrics.json"
OUTPUT_MD = ROOT / "comparison_report.md"


def load_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def calc_metrics(
    results_by_id: dict[str, dict[str, Any]],
    ground_truth_by_id: dict[str, dict[str, Any]],
    label_field: str,
    positive_values: set[str],
) -> dict[str, Any]:
    tp = fp = fn = tn = 0
    deferred = 0

    for clause_id, gt in ground_truth_by_id.items():
        if clause_id not in results_by_id:
            continue

        pred = results_by_id[clause_id].get(label_field)
        actual_void = gt.get("expected_void") == 1

        if pred in positive_values:
            if actual_void:
                tp += 1
            else:
                fp += 1
        elif pred in {"NEEDS_REVIEW", "NOT_CHECKED"}:
            deferred += 1
        else:
            if actual_void:
                fn += 1
            else:
                tn += 1

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    total_void = sum(1 for gt in ground_truth_by_id.values() if gt.get("expected_void") == 1)
    dangerous_miss_rate = fn / total_void if total_void > 0 else 0.0

    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "deferred": deferred,
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "dangerous_miss_rate": round(dangerous_miss_rate, 3),
    }


def main() -> None:
    ground_truth = load_json(GROUND_TRUTH)
    mcp_results = load_json(MCP_RESULTS)
    vanilla_results = load_json(VANILLA_RESULTS)

    gt_by_id = {str(item["clause_id"]): item for item in ground_truth}
    mcp_by_id = {str(item["clause_id"]): item for item in mcp_results}
    vanilla_by_id = {str(item["clause_id"]): item for item in vanilla_results}

    mcp_metrics = calc_metrics(mcp_by_id, gt_by_id, "silent_law_status", {"VOID"})
    vanilla_metrics = calc_metrics(vanilla_by_id, gt_by_id, "prediction", {"VOID"})

    out = {
        "dataset": "d4br4/agb-de",
        "n_ground_truth": len(gt_by_id),
        "mcp": mcp_metrics,
        "vanilla": vanilla_metrics,
        "baselines": {
            "best_published": {"precision": 0.51, "recall": 0.57, "f1": 0.54},
            "gpt_3_5": {"precision": 0.06, "recall": 0.92, "f1": 0.11},
        },
    }

    with OUTPUT_JSON.open("w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    report = f"""## AGB-DE A/B Comparison Report

### Data
- Ground-truth clauses: **{len(gt_by_id)}**
- Dataset: `d4br4/agb-de`

### Prompt A — Silent Law MCP
- TP: **{mcp_metrics['tp']}**
- FP: **{mcp_metrics['fp']}**
- FN: **{mcp_metrics['fn']}**
- TN: **{mcp_metrics['tn']}**
- Deferred: **{mcp_metrics['deferred']}**
- Precision: **{mcp_metrics['precision']}**
- Recall: **{mcp_metrics['recall']}**
- F1: **{mcp_metrics['f1']}**
- Dangerous Miss Rate: **{mcp_metrics['dangerous_miss_rate']}**

### Prompt B — Vanilla
- TP: **{vanilla_metrics['tp']}**
- FP: **{vanilla_metrics['fp']}**
- FN: **{vanilla_metrics['fn']}**
- TN: **{vanilla_metrics['tn']}**
- Deferred: **{vanilla_metrics['deferred']}**
- Precision: **{vanilla_metrics['precision']}**
- Recall: **{vanilla_metrics['recall']}**
- F1: **{vanilla_metrics['f1']}**
- Dangerous Miss Rate: **{vanilla_metrics['dangerous_miss_rate']}**

### Published Baselines (Braun & Matthes, ACL 2024)
- Best published: **P=0.51 / R=0.57 / F1=0.54**
- GPT-3.5: **P=0.06 / R=0.92 / F1=0.11**

### Quick Comparison
- Silent Law F1: **{mcp_metrics['f1']}**
- Vanilla F1: **{vanilla_metrics['f1']}**
- Silent Law beats baseline (0.54): **{'YES' if mcp_metrics['f1'] > 0.54 else 'NO'}**
- Vanilla beats baseline (0.54): **{'YES' if vanilla_metrics['f1'] > 0.54 else 'NO'}**
"""

    with OUTPUT_MD.open("w", encoding="utf-8") as f:
        f.write(report)

    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
