# Copyright 2026 Jasper Michieka
# Licensed under the Apache License, Version 2.0
# See LICENSE file for details

"""
Output formatting for § 309 BGB compliance check results.
Produces structured, human-readable audit reports.

P1 Critical Fixes:
  - checks_performed included in output (show the work)
  - knowledge_base_version included in output (auditability)
  - disclaimer included in output (AGB assumption)
  - confidence included in all results
"""

from silent_law.validation.models import (
    ValidationResult, ClauseCheckResult, ContractCheckResult,
    ComplianceStatus, Regime
)


def format_validation_result(result: ValidationResult) -> dict:
    """Convert a ValidationResult to a clean dict for JSON/MCP output."""
    out: dict = {
        "status": result.status.value,
        "paragraph": result.paragraph,
        "confidence": result.confidence,
    }

    if result.checks_performed:
        out["checks_performed"] = result.checks_performed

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
    elif result.status == ComplianceStatus.INDICATIVE_VIOLATION:
        out["indicative_violation"] = {
            "prohibition": result.paragraph,
            "sub_provision": result.sub_provision_id,
            "reason_de": result.reason_de,
            "reason_en": result.reason_en,
            "severity": result.severity,
            "b2b_note": result.needs_review_reason,
        }
        if result.extracted_value:
            out["indicative_violation"]["extracted_value"] = result.extracted_value
        if result.threshold_applied:
            out["indicative_violation"]["threshold_applied"] = result.threshold_applied
    elif result.status == ComplianceStatus.NEEDS_REVIEW:
        out["needs_review"] = {
            "reason": result.needs_review_reason,
            "confidence": result.confidence,
        }
    elif result.status == ComplianceStatus.VALID:
        out["valid_detail"] = {
            "prohibition_checked": result.paragraph,
            "prohibition_id": result.prohibition_id,
        }
    return out


def format_clause_result(clause_result: ClauseCheckResult) -> dict:
    out: dict = {
        "clause_index": clause_result.clause_index,
        "clause_text": clause_result.clause_text[:300] + "..." if len(clause_result.clause_text) > 300 else clause_result.clause_text,
        "clause_type": clause_result.clause_type.value if clause_result.clause_type else None,
        "overall_status": clause_result.overall_status.value,
    }
    if clause_result.regime:
        out["regime"] = clause_result.regime.value
    if clause_result.violations:
        out["violations"] = [format_validation_result(v) for v in clause_result.violations]
    if clause_result.indicative_violations:
        out["indicative_violations"] = [format_validation_result(v) for v in clause_result.indicative_violations]
    if clause_result.needs_review:
        out["needs_review"] = [format_validation_result(v) for v in clause_result.needs_review]
    if clause_result.valid_checks:
        out["valid_checks"] = [format_validation_result(v) for v in clause_result.valid_checks]
    return out


def format_contract_result(contract_result: ContractCheckResult) -> dict:
    summary_lines = []

    void_count = contract_result.void_clauses
    indicative_count = contract_result.indicative_violation_clauses
    review_count = contract_result.needs_review_clauses
    total = contract_result.total_clauses_checked
    regime = contract_result.regime

    if void_count > 0:
        summary_lines.append(
            f"ALERT: {void_count} void clause(s) found out of {total} checked. "
            f"These clauses violate § 309 BGB and are replaced by statutory default rules."
        )
    if indicative_count > 0:
        summary_lines.append(
            f"INDICATIVE: {indicative_count} clause(s) match § 309 BGB prohibitions "
            f"with indicative effect (Indizwirkung) under § 310 Abs. 1 BGB. "
            f"A § 307 BGB balancing test is required for each."
        )
    if review_count > 0:
        summary_lines.append(
            f"REVIEW REQUIRED: {review_count} clause(s) require manual review by a qualified lawyer."
        )
    if void_count == 0 and indicative_count == 0 and review_count == 0:
        summary_lines.append(f"No § 309 BGB violations detected in {total} checked clause(s).")

    if regime == Regime.B2B:
        summary_lines.append(
            "REGIME: B2B. § 309 BGB prohibitions carry indicative effect (Indizwirkung) "
            "under § 310 Abs. 1 BGB. Voidness requires a § 307 BGB balancing test. "
            "This tool does not replace legal advice."
        )

    return {
        "summary": " | ".join(summary_lines),
        "regime": regime.value if regime else Regime.B2C_AGB.value,
        "knowledge_base_version": contract_result.knowledge_base_version,
        "disclaimer": contract_result.disclaimer,
        "statistics": {
            "total_clauses_checked": total,
            "void_clauses": void_count,
            "indicative_violation_clauses": indicative_count,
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

    regime = contract_result.regime or Regime.B2C_AGB
    lines.append(f"Regime           : {regime.value}")
    lines.append(f"KB Version       : {contract_result.knowledge_base_version}")

    total = contract_result.total_clauses_checked
    void_n = contract_result.void_clauses
    indicative_n = contract_result.indicative_violation_clauses
    review_n = contract_result.needs_review_clauses
    valid_n = contract_result.valid_clauses

    lines.append(f"Clauses analyzed : {total}")
    if regime == Regime.B2C_AGB:
        lines.append(f"VOID (§ 309 BGB) : {void_n}")
    if indicative_n > 0 or regime == Regime.B2B:
        lines.append(f"INDICATIVE       : {indicative_n}")
    lines.append(f"NEEDS REVIEW     : {review_n}")
    lines.append(f"VALID            : {valid_n}")
    lines.append("")

    for cr in contract_result.clause_results:
        lines.append("-" * 70)
        excerpt = cr.clause_text[:200] + "..." if len(cr.clause_text) > 200 else cr.clause_text
        lines.append(f"[{cr.overall_status.value}] Clause {cr.clause_index}")
        lines.append(f"Text: {excerpt}")
        lines.append("")

        for v in cr.violations:
            lines.append(f"  VOID — {v.paragraph} (confidence: {v.confidence})")
            if v.sub_provision_id:
                lines.append(f"  Sub-provision: {v.sub_provision_id}")
            lines.append(f"  Reason (DE): {v.reason_de}")
            lines.append(f"  Reason (EN): {v.reason_en}")
            if v.threshold_applied:
                lines.append(f"  Threshold: {v.threshold_applied}")
            lines.append(f"  Substitution: {v.substitution_rule}")
            lines.append(f"  Effect (EN): {v.substitution_effect_en}")
            if v.checks_performed:
                lines.append(f"  Checks: {', '.join(v.checks_performed)}")
            lines.append("")

        for iv in cr.indicative_violations:
            lines.append(f"  INDICATIVE VIOLATION — {iv.paragraph} (confidence: {iv.confidence})")
            if iv.sub_provision_id:
                lines.append(f"  Sub-provision: {iv.sub_provision_id}")
            lines.append(f"  Reason (DE): {iv.reason_de}")
            lines.append(f"  Reason (EN): {iv.reason_en}")
            if iv.threshold_applied:
                lines.append(f"  Threshold: {iv.threshold_applied}")
            lines.append(f"  B2B Note: {iv.needs_review_reason}")
            if iv.checks_performed:
                lines.append(f"  Checks: {', '.join(iv.checks_performed)}")
            lines.append("")

        for r in cr.needs_review:
            lines.append(f"  NEEDS REVIEW — {r.paragraph or 'General'} (confidence: {r.confidence})")
            lines.append(f"  Reason: {r.needs_review_reason}")
            if r.checks_performed:
                lines.append(f"  Checks: {', '.join(r.checks_performed)}")
            lines.append("")

        if cr.valid_checks:
            checked = [vc.paragraph or vc.prohibition_id for vc in cr.valid_checks if vc.paragraph or vc.prohibition_id]
            if checked:
                lines.append(f"  VALID — Checked against: {', '.join(checked)}. No violations found.")
            lines.append("")

    lines.append("=" * 70)
    if regime == Regime.B2B:
        lines.append("Regime: B2B — § 309 BGB carries indicative effect (Indizwirkung)")
        lines.append("under § 310 Abs. 1 BGB. Voidness requires § 307 balancing test.")
    else:
        lines.append("Statutory basis: § 309 BGB (Klauselverbote ohne Wertungsmöglichkeit)")
        lines.append("Voidness consequence: § 306 BGB (contract otherwise remains effective;")
        lines.append("  void clauses replaced by statutory default rules, § 306 Abs. 2 BGB)")
    lines.append("")
    lines.append(f"DISCLAIMER: {contract_result.disclaimer}")
    lines.append("=" * 70)

    return "\n".join(lines)
