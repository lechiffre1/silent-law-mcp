"""Generate final benchmark reports and export AGB-DE dataset locally."""

from __future__ import annotations

import glob
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pandas as pd
from datasets import Dataset, concatenate_datasets, load_dataset


ROOT = Path("benchmark")
MCP_GLOB = str(ROOT / "results_mcp" / "test_batch_*_mcp.json")
VAN_GLOB = str(ROOT / "results_vanilla" / "test_batch_*_vanilla.json")
GT_PATH = ROOT / "ground_truth_test.json"

OUT_METRICS = ROOT / "comparison_metrics_from_batches.json"
OUT_REPORT = ROOT / "final_benchmark_report.md"
OUT_ERRORS = ROOT / "error_analysis.md"
OUT_MCP_MERGED = ROOT / "results_mcp" / "test_run_mcp_from_batches.json"
OUT_VAN_MERGED = ROOT / "results_vanilla" / "test_run_vanilla_from_batches.json"

DATASET_EXPORT_DIR = ROOT / "dataset" / "local_export"


def load_json(path: str | Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def merge_batch_results(pattern: str) -> list[dict[str, Any]]:
    files = sorted(glob.glob(pattern))
    merged: list[dict[str, Any]] = []
    for file_path in files:
        merged.extend(load_json(file_path))
    merged.sort(key=lambda x: int(x["clause_id"]))
    return merged


def calc_metrics(
    results_by_id: dict[str, dict[str, Any]],
    ground_truth_by_id: dict[str, dict[str, Any]],
    label_field: str,
    positive_values: set[str],
) -> dict[str, float | int]:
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
    total_void = sum(1 for gt in ground_truth_by_id.values() if gt.get("expected_void") == 1)
    dangerous_miss_rate = fn / total_void if total_void else 0.0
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


def key_topics(gt_row: dict[str, Any]) -> str:
    topics = gt_row.get("topics") or []
    if not topics:
        return "(none)"
    return ",".join(sorted(topics))


def build_error_clusters(
    mcp_by_id: dict[str, dict[str, Any]],
    vanilla_by_id: dict[str, dict[str, Any]],
    gt_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    mcp_valid_on_void: list[dict[str, Any]] = []
    mcp_void_on_valid: list[dict[str, Any]] = []
    van_valid_on_void: list[dict[str, Any]] = []
    van_void_on_valid: list[dict[str, Any]] = []

    for cid, gt in gt_by_id.items():
        actual_void = gt["expected_void"] == 1
        mcp = mcp_by_id.get(cid)
        van = vanilla_by_id.get(cid)
        if mcp:
            status = mcp.get("silent_law_status")
            if status == "VALID" and actual_void:
                mcp_valid_on_void.append({"cid": cid, "gt": gt, "row": mcp})
            if status == "VOID" and not actual_void:
                mcp_void_on_valid.append({"cid": cid, "gt": gt, "row": mcp})
        if van:
            pred = van.get("prediction")
            if pred == "VALID" and actual_void:
                van_valid_on_void.append({"cid": cid, "gt": gt, "row": van})
            if pred == "VOID" and not actual_void:
                van_void_on_valid.append({"cid": cid, "gt": gt, "row": van})

    def cluster_by_topic(items: list[dict[str, Any]]) -> list[tuple[str, int]]:
        counter: Counter[str] = Counter()
        for x in items:
            for t in (x["gt"].get("topics") or ["(none)"]):
                counter[t] += 1
        return counter.most_common(15)

    def cluster_mcp_routing(items: list[dict[str, Any]]) -> list[tuple[str, int]]:
        counter: Counter[str] = Counter()
        for x in items:
            counter[x["row"].get("prerouting_category") or "(none)"] += 1
        return counter.most_common(15)

    return {
        "mcp_valid_on_void": mcp_valid_on_void,
        "mcp_void_on_valid": mcp_void_on_valid,
        "van_valid_on_void": van_valid_on_void,
        "van_void_on_valid": van_void_on_valid,
        "clusters": {
            "mcp_valid_on_void_topics": cluster_by_topic(mcp_valid_on_void),
            "mcp_void_on_valid_topics": cluster_by_topic(mcp_void_on_valid),
            "van_valid_on_void_topics": cluster_by_topic(van_valid_on_void),
            "van_void_on_valid_topics": cluster_by_topic(van_void_on_valid),
            "mcp_valid_on_void_prerouting": cluster_mcp_routing(mcp_valid_on_void),
            "mcp_void_on_valid_prerouting": cluster_mcp_routing(mcp_void_on_valid),
        },
    }


def write_error_report(path: Path, errors: dict[str, Any]) -> None:
    lines: list[str] = []
    lines.append("## Error Analysis")
    lines.append("")
    lines.append("### Failure Volumes")
    lines.append(f"- MCP VALID on void (dangerous misses): **{len(errors['mcp_valid_on_void'])}**")
    lines.append(f"- MCP VOID on valid (over-triggers): **{len(errors['mcp_void_on_valid'])}**")
    lines.append(f"- Vanilla VALID on void (dangerous misses): **{len(errors['van_valid_on_void'])}**")
    lines.append(f"- Vanilla VOID on valid (over-triggers): **{len(errors['van_void_on_valid'])}**")
    lines.append("")

    lines.append("### MCP Dangerous Miss Clusters (VALID on void)")
    if errors["clusters"]["mcp_valid_on_void_topics"]:
        for topic, n in errors["clusters"]["mcp_valid_on_void_topics"]:
            lines.append(f"- topic `{topic}`: {n}")
    else:
        lines.append("- none")
    lines.append("")

    lines.append("### MCP Over-trigger Clusters (VOID on valid)")
    if errors["clusters"]["mcp_void_on_valid_topics"]:
        for topic, n in errors["clusters"]["mcp_void_on_valid_topics"]:
            lines.append(f"- topic `{topic}`: {n}")
    else:
        lines.append("- none")
    lines.append("")

    lines.append("### Vanilla Dangerous Miss Clusters (VALID on void)")
    if errors["clusters"]["van_valid_on_void_topics"]:
        for topic, n in errors["clusters"]["van_valid_on_void_topics"]:
            lines.append(f"- topic `{topic}`: {n}")
    else:
        lines.append("- none")
    lines.append("")

    lines.append("### Vanilla Over-trigger Clusters (VOID on valid)")
    if errors["clusters"]["van_void_on_valid_topics"]:
        for topic, n in errors["clusters"]["van_void_on_valid_topics"]:
            lines.append(f"- topic `{topic}`: {n}")
    else:
        lines.append("- none")
    lines.append("")

    lines.append("### MCP Dangerous Miss Samples")
    for item in errors["mcp_valid_on_void"][:20]:
        row = item["row"]
        lines.append(
            f"- clause `{item['cid']}` | topics `{','.join(item['gt'].get('topics') or [])}` | "
            f"status `{row.get('silent_law_status')}` | prerouting `{row.get('prerouting_category')}` | "
            f"text `{row.get('clause_text_truncated')}`"
        )
    if not errors["mcp_valid_on_void"]:
        lines.append("- none")
    lines.append("")

    lines.append("### MCP Over-trigger Samples")
    for item in errors["mcp_void_on_valid"][:20]:
        row = item["row"]
        lines.append(
            f"- clause `{item['cid']}` | topics `{','.join(item['gt'].get('topics') or [])}` | "
            f"prohibition `{row.get('prohibition_cited')}` | text `{row.get('clause_text_truncated')}`"
        )
    if not errors["mcp_void_on_valid"]:
        lines.append("- none")
    lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")


def write_final_report(
    path: Path,
    mcp_metrics: dict[str, Any],
    van_metrics: dict[str, Any],
    n: int,
    errors: dict[str, Any],
) -> None:
    lines: list[str] = []
    lines.append("## Final Benchmark Report")
    lines.append("")
    lines.append("### Scope")
    lines.append("- Dataset: `d4br4/agb-de`")
    lines.append("- Split: `test`")
    lines.append(f"- Clauses scored: **{n}**")
    lines.append("")
    lines.append("### Prompt A (Silent Law MCP) Metrics")
    for key in ("tp", "fp", "fn", "tn", "deferred", "precision", "recall", "f1", "dangerous_miss_rate"):
        lines.append(f"- {key}: **{mcp_metrics[key]}**")
    lines.append("")
    lines.append("### Prompt B (Vanilla, same model, no tools) Metrics")
    for key in ("tp", "fp", "fn", "tn", "deferred", "precision", "recall", "f1", "dangerous_miss_rate"):
        lines.append(f"- {key}: **{van_metrics[key]}**")
    lines.append("")
    lines.append("### Baseline Reference")
    lines.append("- Best published baseline: **P=0.51 / R=0.57 / F1=0.54**")
    lines.append("- GPT-3.5 baseline: **P=0.06 / R=0.92 / F1=0.11**")
    lines.append("")
    lines.append("### Error Summary")
    lines.append(f"- MCP dangerous misses (VALID on void): **{len(errors['mcp_valid_on_void'])}**")
    lines.append(f"- MCP over-triggers (VOID on valid): **{len(errors['mcp_void_on_valid'])}**")
    lines.append(f"- Vanilla dangerous misses (VALID on void): **{len(errors['van_valid_on_void'])}**")
    lines.append(f"- Vanilla over-triggers (VOID on valid): **{len(errors['van_void_on_valid'])}**")
    lines.append("")
    lines.append("### Artifacts")
    lines.append(f"- Metrics JSON: `{OUT_METRICS}`")
    lines.append(f"- Error analysis: `{OUT_ERRORS}`")
    lines.append(f"- Merged MCP outputs: `{OUT_MCP_MERGED}`")
    lines.append(f"- Merged vanilla outputs: `{OUT_VAN_MERGED}`")
    lines.append(f"- Dataset export folder: `{DATASET_EXPORT_DIR}`")
    lines.append("")
    lines.append("### Dataset Format Recommendation")
    lines.append("- Primary: `Parquet` (compact, typed, fastest for analytics)")
    lines.append("- Secondary: `JSONL` (easy line-by-line inspection and interoperability)")
    lines.append("- Reproducibility: Hugging Face `save_to_disk` snapshot")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def export_dataset() -> dict[str, str]:
    DATASET_EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    ds = load_dataset("d4br4/agb-de")
    train = ds["train"]
    test = ds["test"]
    full = concatenate_datasets([train, test])

    # Save a reproducible HF snapshot
    hf_dir = DATASET_EXPORT_DIR / "hf_dataset_snapshot"
    full.save_to_disk(str(hf_dir))

    # Parquet exports
    train_parquet = DATASET_EXPORT_DIR / "agb_de_train.parquet"
    test_parquet = DATASET_EXPORT_DIR / "agb_de_test.parquet"
    full_parquet = DATASET_EXPORT_DIR / "agb_de_full.parquet"
    train.to_pandas().to_parquet(train_parquet, index=False)
    test.to_pandas().to_parquet(test_parquet, index=False)
    full.to_pandas().to_parquet(full_parquet, index=False)

    # JSONL export
    full_jsonl = DATASET_EXPORT_DIR / "agb_de_full.jsonl"
    with full_jsonl.open("w", encoding="utf-8") as f:
        for row in full:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    return {
        "hf_snapshot": str(hf_dir),
        "train_parquet": str(train_parquet),
        "test_parquet": str(test_parquet),
        "full_parquet": str(full_parquet),
        "full_jsonl": str(full_jsonl),
    }


def main() -> None:
    gt = load_json(GT_PATH)
    mcp_rows = merge_batch_results(MCP_GLOB)
    van_rows = merge_batch_results(VAN_GLOB)

    OUT_MCP_MERGED.parent.mkdir(parents=True, exist_ok=True)
    OUT_VAN_MERGED.parent.mkdir(parents=True, exist_ok=True)
    with OUT_MCP_MERGED.open("w", encoding="utf-8") as f:
        json.dump(mcp_rows, f, ensure_ascii=False, indent=2)
    with OUT_VAN_MERGED.open("w", encoding="utf-8") as f:
        json.dump(van_rows, f, ensure_ascii=False, indent=2)

    gt_by_id = {str(x["clause_id"]): x for x in gt}
    mcp_by_id = {str(x["clause_id"]): x for x in mcp_rows}
    van_by_id = {str(x["clause_id"]): x for x in van_rows}

    mcp_metrics = calc_metrics(mcp_by_id, gt_by_id, "silent_law_status", {"VOID"})
    van_metrics = calc_metrics(van_by_id, gt_by_id, "prediction", {"VOID"})

    errors = build_error_clusters(mcp_by_id, van_by_id, gt_by_id)
    write_error_report(OUT_ERRORS, errors)
    write_final_report(OUT_REPORT, mcp_metrics, van_metrics, len(gt_by_id), errors)

    export_paths = export_dataset()

    out = {
        "dataset": "d4br4/agb-de[test]",
        "n_ground_truth": len(gt_by_id),
        "mcp": mcp_metrics,
        "vanilla": van_metrics,
        "baselines": {
            "best_published": {"precision": 0.51, "recall": 0.57, "f1": 0.54},
            "gpt_3_5": {"precision": 0.06, "recall": 0.92, "f1": 0.11},
        },
        "artifacts": {
            "final_report": str(OUT_REPORT),
            "error_report": str(OUT_ERRORS),
            "mcp_merged": str(OUT_MCP_MERGED),
            "vanilla_merged": str(OUT_VAN_MERGED),
            "dataset_exports": export_paths,
        },
    }
    OUT_METRICS.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
