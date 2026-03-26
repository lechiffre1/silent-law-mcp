"""Run Prompt-A benchmark with real LLM extraction + Silent Law checker.

This script follows the protocol:
1) Pre-route each clause using PRE_ROUTE_CLAUSE_PROMPT
2) If in-scope/ambiguous, extract structured data using EXTRACT_MULTI_ELEMENT_CLAUSE_PROMPT
3) Call deterministic Silent Law checker (check_clause)
4) Record full audit trail and compute metric sets A/B/C

Usage:
  set OPENAI_API_KEY=...
  python benchmark/run_prompt_a_true_protocol.py
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from datasets import load_dataset
from openai import OpenAI


# Make project imports work when script is run from benchmark/ directory.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from silent_law.extraction.prompts import (  # noqa: E402
    SYSTEM_PROMPT,
    PRE_ROUTE_CLAUSE_PROMPT,
    EXTRACT_MULTI_ELEMENT_CLAUSE_PROMPT,
)
from wrappers.mcp_server import check_clause  # noqa: E402


def clean_text(text: str | None) -> str:
    return (text or "").replace("\r", " ").replace("\n", " ").strip()


def truncate_200(text: str) -> str:
    return clean_text(text)[:200]


def extract_first_json_object(text: str) -> dict[str, Any]:
    """Parse first JSON object from model output."""
    stripped = text.strip()
    # Fast path: direct JSON
    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Remove ```json fences if present
    fenced = re.sub(r"^```(?:json)?\s*|\s*```$", "", stripped, flags=re.I | re.S).strip()
    try:
        parsed = json.loads(fenced)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Last attempt: find the first {...} block
    match = re.search(r"\{.*\}", stripped, flags=re.S)
    if not match:
        raise ValueError("No JSON object found in model output")
    parsed = json.loads(match.group(0))
    if not isinstance(parsed, dict):
        raise ValueError("Parsed JSON is not an object")
    return parsed


def llm_json(client: OpenAI, model: str, prompt: str) -> tuple[dict[str, Any], str]:
    """Call LLM with temperature=0 and return parsed JSON + raw text."""
    # Use chat.completions for explicit temperature handling.
    resp = client.chat.completions.create(
        model=model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    )
    text = resp.choices[0].message.content or "{}"
    return extract_first_json_object(text), text


def score_metrics(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute Metric Sets A/B/C exactly per protocol."""
    # Metric Set A
    tp = sum(1 for r in results if r["silent_law_status"] == "VOID" and r["expected_void"] == 1)
    fp = sum(1 for r in results if r["silent_law_status"] == "VOID" and r["expected_void"] == 0)
    fn = sum(1 for r in results if r["silent_law_status"] != "VOID" and r["expected_void"] == 1)
    tn = sum(1 for r in results if r["silent_law_status"] != "VOID" and r["expected_void"] == 0)
    precision_a = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall_a = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1_a = 2 * precision_a * recall_a / (precision_a + recall_a) if (precision_a + recall_a) > 0 else 0.0

    # Metric Set B
    void_on_void = sum(1 for r in results if r["silent_law_status"] == "VOID" and r["expected_void"] == 1)
    void_on_valid = sum(1 for r in results if r["silent_law_status"] == "VOID" and r["expected_void"] == 0)
    valid_on_valid = sum(1 for r in results if r["silent_law_status"] == "VALID" and r["expected_void"] == 0)
    valid_on_void = sum(1 for r in results if r["silent_law_status"] == "VALID" and r["expected_void"] == 1)
    review_on_void = sum(1 for r in results if r["silent_law_status"] == "NEEDS_REVIEW" and r["expected_void"] == 1)
    review_on_valid = sum(1 for r in results if r["silent_law_status"] == "NEEDS_REVIEW" and r["expected_void"] == 0)
    total_void = sum(1 for r in results if r["expected_void"] == 1)
    dangerous_miss_rate = valid_on_void / total_void if total_void > 0 else 0.0

    # Metric Set C by topic
    topic_results: dict[str, dict[str, int]] = defaultdict(
        lambda: {"tp": 0, "fp": 0, "fn": 0, "tn": 0, "deferred": 0}
    )
    for r in results:
        for topic in r["topics"]:
            if r["silent_law_status"] == "VOID" and r["expected_void"] == 1:
                topic_results[topic]["tp"] += 1
            elif r["silent_law_status"] == "VOID" and r["expected_void"] == 0:
                topic_results[topic]["fp"] += 1
            elif r["silent_law_status"] != "VOID" and r["expected_void"] == 1:
                if r["silent_law_status"] == "NEEDS_REVIEW":
                    topic_results[topic]["deferred"] += 1
                else:
                    topic_results[topic]["fn"] += 1
            else:
                topic_results[topic]["tn"] += 1

    topic_metrics: dict[str, dict[str, Any]] = {}
    for topic, values in sorted(topic_results.items()):
        p = values["tp"] / (values["tp"] + values["fp"]) if (values["tp"] + values["fp"]) > 0 else 0.0
        r = values["tp"] / (values["tp"] + values["fn"] + values["deferred"]) if (
            values["tp"] + values["fn"] + values["deferred"]
        ) > 0 else 0.0
        topic_metrics[topic] = {
            **values,
            "precision": round(p, 3),
            "recall": round(r, 3),
        }

    return {
        "metric_set_a_binary": {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "precision": round(precision_a, 3),
            "recall": round(recall_a, 3),
            "f1": round(f1_a, 3),
            "baseline_to_beat_f1": 0.54,
        },
        "metric_set_b_three_status": {
            "void_on_void": void_on_void,
            "void_on_valid": void_on_valid,
            "valid_on_valid": valid_on_valid,
            "valid_on_void": valid_on_void,
            "review_on_void": review_on_void,
            "review_on_valid": review_on_valid,
            "dangerous_miss_rate": round(dangerous_miss_rate, 3),
            "total_void": total_void,
        },
        "metric_set_c_by_topic": topic_metrics,
    }


def write_error_analysis(run_dir: Path, results: list[dict[str, Any]]) -> None:
    """Write qualitative error analysis markdown for FP and dangerous FN."""
    false_positives = [r for r in results if r["silent_law_status"] == "VOID" and r["expected_void"] == 0]
    dangerous_fns = [r for r in results if r["silent_law_status"] == "VALID" and r["expected_void"] == 1]

    lines: list[str] = []
    lines.append("## Benchmark Errors")
    lines.append("")
    lines.append("### Dangerous Misses (VALID on void)")
    if not dangerous_fns:
        lines.append("- None")
    else:
        for r in dangerous_fns:
            lines.append(f"- Clause `{r['clause_id']}`")
            lines.append(f"  - text: `{r['clause_text_excerpt']}`")
            lines.append(f"  - expected_void: `{r['expected_void']}`")
            lines.append(f"  - status: `{r['silent_law_status']}`")
            lines.append(f"  - routing: `{r['routing_result']}`")
            lines.append(f"  - checks: `{r.get('checks_performed')}`")
            lines.append("")
    lines.append("### False Positives (VOID on valid)")
    if not false_positives:
        lines.append("- None")
    else:
        for r in false_positives:
            lines.append(f"- Clause `{r['clause_id']}`")
            lines.append(f"  - text: `{r['clause_text_excerpt']}`")
            lines.append(f"  - expected_void: `{r['expected_void']}`")
            lines.append(f"  - status: `{r['silent_law_status']}`")
            lines.append(f"  - prohibition: `{r.get('prohibition_cited')}`")
            lines.append("")

    with (run_dir / "error_analysis.md").open("w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main() -> None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Set it first, then rerun this script."
        )

    model = os.getenv("BENCHMARK_MODEL", "gpt-4.1-mini")
    split = os.getenv("BENCHMARK_SPLIT", "test")

    client = OpenAI(api_key=api_key)
    ds = load_dataset("d4br4/agb-de")
    data = ds[split]

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")
    run_dir = Path("benchmark") / "runs" / f"{timestamp}_prompt_a_true"
    run_dir.mkdir(parents=True, exist_ok=True)

    metadata = {
        "timestamp_utc": timestamp,
        "dataset": "d4br4/agb-de",
        "dataset_split": split,
        "llm_model": model,
        "temperature": 0,
        "confidence_threshold": 0.75,
        "protocol": "Prompt A true extraction + deterministic checker",
        "silent_law_version": "local_workspace",
    }

    results: list[dict[str, Any]] = []

    for i, item in enumerate(data):
        clause_text = clean_text(item["text"])
        expected_void = 1 if int(item["label"]) == 1 else 0
        topics = item.get("topics") or []

        routing_prompt = PRE_ROUTE_CLAUSE_PROMPT.format(clause_text=clause_text, context="")
        routing_obj, routing_raw = llm_json(client, model, routing_prompt)
        routing_result = routing_obj.get("scope", "AMBIGUOUS")
        routing_conf = routing_obj.get("confidence")

        record: dict[str, Any] = {
            "clause_id": str(i),
            "clause_text_excerpt": truncate_200(clause_text),
            "topics": topics,
            "expected_void": expected_void,
            "routing_result": routing_result,
            "routing_confidence": routing_conf,
            "silent_law_status": "NEEDS_REVIEW",
            "prohibition_cited": None,
            "extraction_confidence": None,
            "verdict_confidence": None,
            "knowledge_base_version": None,
            "checks_performed": None,
            "mcp_called": False,
            "raw_routing_json": routing_obj,
            "raw_routing_text": routing_raw,
            "raw_extraction_json": None,
            "raw_extraction_text": None,
            "raw_checker_json": None,
        }

        if routing_result in {"IN_SCOPE_309", "AMBIGUOUS"}:
            extract_prompt = EXTRACT_MULTI_ELEMENT_CLAUSE_PROMPT.format(clause_text=clause_text, context="")
            extracted_obj, extracted_raw = llm_json(client, model, extract_prompt)
            extracted_data = extracted_obj.get("extracted_data", {})
            review_notes = extracted_obj.get("review_notes", [])
            if isinstance(review_notes, list) and review_notes:
                extracted_data["review_notes"] = review_notes
            if "scope_classification" not in extracted_data:
                extracted_data["scope_classification"] = {
                    "scope": routing_result,
                    "confidence": routing_conf if isinstance(routing_conf, (int, float)) else 0.5,
                    "reasoning": routing_obj.get("reasoning", ""),
                    "statutory_pointers": routing_obj.get("statutory_pointers", ["§ 309 BGB"]),
                    "closest_309_prohibition": routing_obj.get("closest_309_prohibition"),
                }

            checker_raw = check_clause(
                clause_text=clause_text,
                extracted_data_json=json.dumps(extracted_data, ensure_ascii=False),
            )
            checker_obj = json.loads(checker_raw)

            record["mcp_called"] = True
            record["raw_extraction_json"] = extracted_obj
            record["raw_extraction_text"] = extracted_raw
            record["raw_checker_json"] = checker_obj
            record["silent_law_status"] = checker_obj.get("overall_status", "NEEDS_REVIEW")
            record["knowledge_base_version"] = checker_obj.get("knowledge_base_version")

            # Prefer violation, then review, then valid
            source_list = (
                checker_obj.get("violations")
                or checker_obj.get("indicative_violations")
                or checker_obj.get("needs_review")
                or checker_obj.get("valid_checks")
                or []
            )
            if source_list:
                head = source_list[0]
                record["prohibition_cited"] = head.get("paragraph")
                record["verdict_confidence"] = head.get("confidence")
                record["checks_performed"] = head.get("checks_performed")

            # extraction confidence from LLM outputs
            ex_conf = extracted_obj.get("confidence")
            if isinstance(ex_conf, (int, float)):
                record["extraction_confidence"] = float(ex_conf)
            elif isinstance(routing_conf, (int, float)):
                record["extraction_confidence"] = float(routing_conf)
        else:
            record["mcp_called"] = False
            record["silent_law_status"] = "NEEDS_REVIEW"

        results.append(record)

        if (i + 1) % 25 == 0:
            print(f"Processed {i + 1}/{len(data)} clauses...")

    metrics = score_metrics(results)

    with (run_dir / "metadata.json").open("w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    with (run_dir / "raw_results.json").open("w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    with (run_dir / "metrics_summary.json").open("w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)

    write_error_analysis(run_dir, results)

    # Human-readable summary
    summary_lines = [
        "## Prompt A True Run Summary",
        "",
        f"- Run directory: `{run_dir}`",
        f"- Split: `{split}`",
        f"- Clauses: `{len(results)}`",
        f"- Model: `{model}`",
        "- Temperature: `0`",
        "",
        "### Metric Set A (Binary)",
        f"- Precision: **{metrics['metric_set_a_binary']['precision']}**",
        f"- Recall: **{metrics['metric_set_a_binary']['recall']}**",
        f"- F1: **{metrics['metric_set_a_binary']['f1']}**",
        "",
        "### Metric Set B (Three-Status)",
        f"- Dangerous Miss Rate: **{metrics['metric_set_b_three_status']['dangerous_miss_rate']}**",
        f"- VALID on void: **{metrics['metric_set_b_three_status']['valid_on_void']}**",
        f"- NEEDS_REVIEW on void: **{metrics['metric_set_b_three_status']['review_on_void']}**",
    ]
    with (run_dir / "summary.md").open("w", encoding="utf-8") as f:
        f.write("\n".join(summary_lines))

    print(f"Run complete. Outputs written to: {run_dir}")


if __name__ == "__main__":
    main()
