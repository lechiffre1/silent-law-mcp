"""Compare clean test-split Prompt A vs Prompt B results.

Enforces separation: vanilla file must not contain MCP-style fields.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


ROOT = Path("benchmark")
GROUND_TRUTH = ROOT / "ground_truth_test.json"
MCP_RESULTS = ROOT / "results_mcp" / "test_run_mcp_clean.json"
VANILLA_RESULTS = ROOT / "results_vanilla" / "test_run_vanilla_clean.json"
OUTPUT_JSON = ROOT / "comparison_metrics_test_clean.json"
OUTPUT_MD = ROOT / "comparison_report_test_clean.md"


def load_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def validate_separation(vanilla_results: list[dict[str, Any]]) -> None:
    forbidden_fields = {"mcp_called", "silent_law_status", "checks_performed", "prohibition_cited"}
    for i, row in enumerate(vanilla_results):
        overlap = forbidden_fields.intersection(row.keys())
        if overlap:
            raise ValueError(f"Vanilla contamination at index {i}: contains MCP fields {sorted(overlap)}")


def calc_metrics(
    results_by_id: dict[str, dict[str, Any]],
    ground_truth_by_id: dict[str, dict[str, Any]],
    label_field: str,
    positive_values: set[str],
) -> dict[str, Any]:
    tp = fp = fn = tn = deferred = 0
    for cid, gt in ground_truth_by_id.items():
        if cid not in results_by_id:
            continue
        pred = results_by_id[cid].get(label_field)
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
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    total_void = sum(1 for x in ground_truth_by_id.values() if x.get("expected_void") == 1)
    dmr = fn / total_void if total_void else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "deferred": deferred,
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "dangerous_miss_rate": round(dmr, 3),
    }


def main() -> None:
    gt = load_json(GROUND_TRUTH)
    mcp = load_json(MCP_RESULTS)
    vanilla = load_json(VANILLA_RESULTS)

    validate_separation(vanilla)

    gt_by_id = {str(x["clause_id"]): x for x in gt}
    mcp_by_id = {str(x["clause_id"]): x for x in mcp}
    vanilla_by_id = {str(x["clause_id"]): x for x in vanilla}

    m = calc_metrics(mcp_by_id, gt_by_id, "silent_law_status", {"VOID"})
    v = calc_metrics(vanilla_by_id, gt_by_id, "prediction", {"VOID"})

    out = {
        "dataset": "d4br4/agb-de[test]",
        "n_ground_truth": len(gt_by_id),
        "mcp": m,
        "vanilla": v,
        "baselines": {
            "best_published": {"precision": 0.51, "recall": 0.57, "f1": 0.54},
            "gpt_3_5": {"precision": 0.06, "recall": 0.92, "f1": 0.11},
        },
    }

    with OUTPUT_JSON.open("w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    md = f"""## Clean Test-Split A/B Report

### Data
- Split: **test only**
- Clauses: **{len(gt_by_id)}**

### Prompt A (MCP)
- TP: **{m['tp']}** FP: **{m['fp']}** FN: **{m['fn']}** TN: **{m['tn']}** Deferred: **{m['deferred']}**
- Precision: **{m['precision']}** Recall: **{m['recall']}** F1: **{m['f1']}**
- Dangerous Miss Rate: **{m['dangerous_miss_rate']}**

### Prompt B (Vanilla, no MCP)
- TP: **{v['tp']}** FP: **{v['fp']}** FN: **{v['fn']}** TN: **{v['tn']}** Deferred: **{v['deferred']}**
- Precision: **{v['precision']}** Recall: **{v['recall']}** F1: **{v['f1']}**
- Dangerous Miss Rate: **{v['dangerous_miss_rate']}**

### Baselines
- Best published: **P=0.51 / R=0.57 / F1=0.54**
- GPT-3.5: **P=0.06 / R=0.92 / F1=0.11**
"""
    with OUTPUT_MD.open("w", encoding="utf-8") as f:
        f.write(md)

    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
