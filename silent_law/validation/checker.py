# Copyright 2026 Jasper Michieka
# Licensed under the Apache License, Version 2.0
# See LICENSE file for details

"""
High-level orchestration: map extracted clause data to the right validators,
collect results, and build ClauseCheckResult / ContractCheckResult objects.
"""

from .models import (
    ValidationResult, ClauseCheckResult, ContractCheckResult,
    ComplianceStatus, ClauseType,
    PriceClauseData, NachfristClauseData, SetOffClauseData,
    MahnungClauseData, LumpSumDamagesClauseData, ContractualPenaltyClauseData,
    LiabilityClauseData, WarrantyClauseData, DurationClauseData,
    PartySubstitutionClauseData, AgentLiabilityClauseData, ProofBurdenClauseData,
    NoticeFormClauseData, DeemedReceiptClauseData, AssignmentClauseData,
    RetentionClauseData,
)
from .validators import (
    check_309_nr_1, check_309_nr_2, check_309_nr_3, check_309_nr_4,
    check_309_nr_5, check_309_nr_6, check_309_nr_7, check_309_nr_8a,
    check_309_nr_8b, check_309_nr_9, check_309_nr_10, check_309_nr_11,
    check_309_nr_12, check_309_nr_13, check_309_nr_14, check_309_nr_15,
    check_309_nr_16,
)


def _flatten(results: ValidationResult | list[ValidationResult]) -> list[ValidationResult]:
    if isinstance(results, list):
        return results
    return [results]


def check_clause_with_data(
    clause_text: str,
    extracted_data: dict,
    clause_type: ClauseType | None = None,
    clause_index: int | None = None,
) -> ClauseCheckResult:
    """
    Run all applicable validators against a clause given pre-extracted structured data.

    extracted_data is a dict mapping prohibition IDs to Pydantic model instances
    or dicts that will be coerced into the appropriate model.

    Example:
        check_clause_with_data(
            clause_text="Mängelansprüche verjähren in 6 Monaten.",
            extracted_data={
                "309_nr_8a": WarrantyClauseData(
                    contract_type=ContractType.KAUFVERTRAG,
                    is_b2c=True,
                    limitation_period_months=6
                )
            }
        )
    """
    result = ClauseCheckResult(
        clause_text=clause_text,
        clause_type=clause_type,
        clause_index=clause_index,
    )

    # Dispatch each provided data model to the correct validator
    dispatch = {
        "309_nr_1": (check_309_nr_1, PriceClauseData),
        "309_nr_2": (check_309_nr_2, NachfristClauseData),
        "309_nr_3": (check_309_nr_3, SetOffClauseData),
        "309_nr_4": (check_309_nr_4, MahnungClauseData),
        "309_nr_5": (check_309_nr_5, LumpSumDamagesClauseData),
        "309_nr_6": (check_309_nr_6, ContractualPenaltyClauseData),
        "309_nr_7": (check_309_nr_7, LiabilityClauseData),
        "309_nr_8a": (check_309_nr_8a, WarrantyClauseData),
        "309_nr_8b": (check_309_nr_8b, WarrantyClauseData),
        "309_nr_9": (check_309_nr_9, DurationClauseData),
        "309_nr_10": (check_309_nr_10, PartySubstitutionClauseData),
        "309_nr_11": (check_309_nr_11, AgentLiabilityClauseData),
        "309_nr_12": (check_309_nr_12, ProofBurdenClauseData),
        "309_nr_13": (check_309_nr_13, NoticeFormClauseData),
        "309_nr_14": (check_309_nr_14, DeemedReceiptClauseData),
        "309_nr_15": (check_309_nr_15, AssignmentClauseData),
        "309_nr_16": (check_309_nr_16, RetentionClauseData),
    }

    for key, data_value in extracted_data.items():
        if key not in dispatch:
            continue
        validator_fn, model_class = dispatch[key]

        # Coerce dict → model if needed
        if isinstance(data_value, dict):
            try:
                data_value = model_class(**data_value)
            except Exception:
                continue

        validation_results = _flatten(validator_fn(data_value, clause_text))

        for vr in validation_results:
            if vr.status == ComplianceStatus.VOID:
                result.violations.append(vr)
            elif vr.status == ComplianceStatus.NEEDS_REVIEW:
                result.needs_review.append(vr)
            else:
                result.valid_checks.append(vr)

    return result


def aggregate_results(clause_results: list[ClauseCheckResult]) -> ContractCheckResult:
    """Aggregate a list of clause results into a contract-level result."""
    void_n = sum(1 for cr in clause_results if cr.is_void)
    review_n = sum(1 for cr in clause_results if not cr.is_void and cr.requires_human_review)
    valid_n = len(clause_results) - void_n - review_n

    return ContractCheckResult(
        total_clauses_checked=len(clause_results),
        void_clauses=void_n,
        needs_review_clauses=review_n,
        valid_clauses=valid_n,
        clause_results=clause_results,
    )
