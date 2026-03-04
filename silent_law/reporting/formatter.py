# Copyright 2026 Jasper Michieka
# Licensed under the Apache License, Version 2.0
# See LICENSE file for details

"""
Output formatting for § 309 BGB compliance check results.
Produces structured, human-readable audit reports.
"""

from silent_law.validation.models import (
    ValidationResult, ClauseCheckResult, ContractCheckResult, ComplianceStatus
)


def format_validation_result(result: ValidationResult) -> dict:
    """Convert a ValidationResult to a clean dict for JSON/MCP output."""
    out: dict = {
        "status": result.status.value,
        "paragraph": result.paragraph,
    }
    if result.status == ComplianceStatus.VOID:
        out["violation"] = {
            "prohibition": result.paragraph,
            "sub_provision": result.sub_provision_id,
            "reason_de": result.reason_de,
            "reason_en": result.reason_en,
            "severity": result.severity,
        }
        if result.extracted_value:
            out["violation"]["extracted_value"] = result.extracted_value
        if result.threshold_applied:
            out["violation"]["threshold_applied"] = result.threshold_applied
        out["substitution"] = {
            "replacing_statute": result.substitution_rule,
            "effect_de": result.substitution_effect_de,
            "effect_en": result.substitution_effect_en,
        }
    elif result.status == ComplianceStatus.NEEDS_REVIEW:
        out["needs_review"] = {
            "reason": result.needs_review_reason,
            "confidence": result.confidence,
        }
    return out


def format_clause_result(clause_result: ClauseCheckResult) -> dict:
    out: dict = {
        "clause_index": clause_result.clause_index,
        "clause_text": clause_result.clause_text[:300] + "..." if len(clause_result.clause_text) > 300 else clause_result.clause_text,
        "clause_type": clause_result.clause_type.value if clause_result.clause_type else None,
        "overall_status": clause_result.overall_status.value,
    }
    if clause_result.violations:
        out["violations"] = [format_validation_result(v) for v in clause_result.violations]
    if clause_result.needs_review:
        out["needs_review"] = [format_validation_result(v) for v in clause_result.needs_review]
    return out


def format_contract_result(contract_result: ContractCheckResult) -> dict:
    summary_lines = []

    void_count = contract_result.void_clauses
    review_count = contract_result.needs_review_clauses
    total = contract_result.total_clauses_checked

    if void_count > 0:
        summary_lines.append(
            f"ALERT: {void_count} void clause(s) found out of {total} checked. "
            f"These clauses violate § 309 BGB and are replaced by statutory default rules."
        )
    if review_count > 0:
        summary_lines.append(
            f"REVIEW REQUIRED: {review_count} clause(s) require manual review by a qualified lawyer."
        )
    if void_count == 0 and review_count == 0:
        summary_lines.append(f"No § 309 BGB violations detected in {total} checked clause(s).")

    summary_lines.append(
        "DISCLAIMER: This analysis covers § 309 BGB (B2C). "
        "B2B contracts: § 309 prohibitions carry indicative effect (Indizwirkung) under § 307 BGB. "
        "This tool does not replace legal advice."
    )

    return {
        "summary": " | ".join(summary_lines),
        "statistics": {
            "total_clauses_checked": total,
            "void_clauses": void_count,
            "needs_review_clauses": review_count,
            "valid_clauses": contract_result.valid_clauses,
        },
        "clause_results": [
            format_clause_result(cr) for cr in contract_result.clause_results
        ],
    }


def render_text_report(contract_result: ContractCheckResult) -> str:
    """Render a plain-text audit report suitable for terminal or document output."""
    lines = []
    lines.append("=" * 70)
    lines.append("SILENT LAW — § 309 BGB STATUTORY COMPLIANCE REPORT")
    lines.append("=" * 70)
    lines.append("")

    total = contract_result.total_clauses_checked
    void_n = contract_result.void_clauses
    review_n = contract_result.needs_review_clauses
    valid_n = contract_result.valid_clauses

    lines.append(f"Clauses analyzed : {total}")
    lines.append(f"VOID (§ 309 BGB) : {void_n}")
    lines.append(f"NEEDS REVIEW     : {review_n}")
    lines.append(f"VALID            : {valid_n}")
    lines.append("")

    for cr in contract_result.clause_results:
        if cr.overall_status == ComplianceStatus.VALID:
            continue  # Only show violations and reviews

        lines.append("-" * 70)
        excerpt = cr.clause_text[:200] + "..." if len(cr.clause_text) > 200 else cr.clause_text
        lines.append(f"[{cr.overall_status.value}] Clause {cr.clause_index}")
        lines.append(f"Text: {excerpt}")
        lines.append("")

        for v in cr.violations:
            lines.append(f"  VOID — {v.paragraph}")
            if v.sub_provision_id:
                lines.append(f"  Sub-provision: {v.sub_provision_id}")
            lines.append(f"  Reason (DE): {v.reason_de}")
            lines.append(f"  Reason (EN): {v.reason_en}")
            if v.threshold_applied:
                lines.append(f"  Threshold: {v.threshold_applied}")
            lines.append(f"  Substitution: {v.substitution_rule}")
            lines.append(f"  Effect (EN): {v.substitution_effect_en}")
            lines.append("")

        for r in cr.needs_review:
            lines.append(f"  NEEDS REVIEW — {r.paragraph}")
            lines.append(f"  Reason: {r.needs_review_reason}")
            lines.append("")

    lines.append("=" * 70)
    lines.append("Statutory basis: § 309 BGB (Klauselverbote ohne Wertungsmöglichkeit)")
    lines.append("Voidness consequence: § 306 BGB (contract otherwise remains effective;")
    lines.append("  void clauses replaced by statutory default rules, § 306 Abs. 2 BGB)")
    lines.append("DISCLAIMER: This report is for informational purposes only.")
    lines.append("It does not constitute legal advice. Consult a qualified German lawyer.")
    lines.append("=" * 70)

    return "\n".join(lines)
