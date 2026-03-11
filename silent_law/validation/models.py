# Copyright 2026 Jasper Michieka
# Licensed under the Apache License, Version 2.0
# See LICENSE file for details

"""
Pydantic models for clause data and validation results.

Design principle: LLM extracts structured data into these models.
Deterministic validators consume them and produce ValidationResult objects.
The LLM never touches the compliance decision.
"""

from enum import Enum
from typing import Optional, Any
from pydantic import BaseModel, Field


# ─── Constants ────────────────────────────────────────────────────────────────

# Confidence threshold for extraction layer — UNCALIBRATED (provisional).
# Proper calibration requires running 50+ clauses with known correct
# classifications, recording confidence scores, and plotting precision/recall
# at different thresholds. Use 0.75 for now, document as uncalibrated.
CONFIDENCE_THRESHOLD = 0.75

# AGB assumption disclaimer — included in every compliance verdict.
AGB_DISCLAIMER = (
    "This analysis assumes the clause is part of pre-formulated standard terms "
    "(AGB) within the meaning of § 305 Abs. 1 BGB. Individually negotiated "
    "clauses are not subject to § 309 BGB. This tool does not constitute "
    "legal advice."
)


class ComplianceStatus(str, Enum):
    VALID = "VALID"
    VOID = "VOID"
    INDICATIVE_VIOLATION = "INDICATIVE_VIOLATION"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class Regime(str, Enum):
    B2C_AGB = "B2C_AGB"
    B2B = "B2B"
    INDIVIDUAL = "individual"


class GoodsCondition(str, Enum):
    NEW = "new"
    USED = "used"
    UNKNOWN = "unknown"


class ContractType(str, Enum):
    KAUFVERTRAG = "Kaufvertrag"          # Sales contract
    WERKVERTRAG = "Werkvertrag"          # Works/service contract
    DIENSTVERTRAG = "Dienstvertrag"      # Employment/service contract
    MIETVERTRAG = "Mietvertrag"          # Rental contract
    DAUERSCHULDVERHÄLTNIS = "Dauerschuldverhältnis"  # Continuing obligation
    UNKNOWN = "unknown"


class ScopeClassification(str, Enum):
    """Pre-routing scope classification for AGB clauses.

    Determined by the LLM before the § 309 symbolic engine runs.
    Prevents shoehorning out-of-scope clauses into the nearest § 309 prohibition.
    """
    IN_SCOPE_309 = "IN_SCOPE_309"                # Clause falls within § 309 BGB scope
    OUT_OF_SCOPE_305c = "OUT_OF_SCOPE_305c"      # Surprising clause (§ 305c BGB)
    OUT_OF_SCOPE_307 = "OUT_OF_SCOPE_307"        # General fairness control (§ 307 BGB)
    OUT_OF_SCOPE_308 = "OUT_OF_SCOPE_308"        # Grey list (§ 308 BGB)
    AMBIGUOUS = "AMBIGUOUS"                      # Unclear scope — proceed with lower confidence


class ClauseType(str, Enum):
    PRICE = "price"
    WARRANTY = "warranty"
    LIABILITY = "liability"
    DURATION = "duration"
    TERMINATION = "termination"
    PAYMENT = "payment"
    ASSIGNMENT = "assignment"
    SET_OFF = "set_off"
    RETENTION = "retention"
    PROOF = "proof"
    NOTICE_FORM = "notice_form"
    DEEMED_RECEIPT = "deemed_receipt"
    PARTY_SUBSTITUTION = "party_substitution"
    AGENT_LIABILITY = "agent_liability"
    CONTRACTUAL_PENALTY = "contractual_penalty"
    LUMP_SUM_DAMAGES = "lump_sum_damages"
    UNKNOWN = "unknown"


class ValidationResult(BaseModel):
    """Result of a single prohibition check against a single clause.

    Confidence semantics:
      - 1.0: Deterministic check — threshold-based, no ambiguity
      - 0.8-0.9: High confidence, minor ambiguity in extraction
      - 0.5-0.7: Moderate confidence, complex or indirect clause language
      - Below 0.5: Low confidence, clause may be misclassified
      - Below CONFIDENCE_THRESHOLD (0.75): → NEEDS_REVIEW
    """
    status: ComplianceStatus
    prohibition_id: Optional[str] = None
    paragraph: Optional[str] = None
    sub_provision_id: Optional[str] = None
    clause_text: Optional[str] = None
    reason_de: Optional[str] = None
    reason_en: Optional[str] = None
    extracted_value: Optional[Any] = None
    threshold_applied: Optional[Any] = None
    substitution_rule: Optional[str] = None
    substitution_effect_de: Optional[str] = None
    substitution_effect_en: Optional[str] = None
    severity: Optional[str] = None  # HIGH, MEDIUM, LOW
    needs_review_reason: Optional[str] = None
    confidence: float = 1.0  # Default 1.0 for deterministic checks
    extraction_confidence: Optional[float] = None  # LLM's self-assessed confidence in extraction
    verdict_confidence: Optional[float] = None  # min(extraction_confidence, rule_match_confidence)
    checks_performed: list[str] = Field(
        default_factory=list,
        description="List of sub-checks performed (e.g. 'limitation_period_check', 'personal_injury_check'). "
                    "Populated for auditability — shows the work even for VALID results."
    )


class ClauseCheckResult(BaseModel):
    """All validation results for a single clause."""
    clause_text: str
    clause_type: Optional[ClauseType] = None
    clause_index: Optional[int] = None
    regime: Optional[Regime] = None
    violations: list[ValidationResult] = Field(default_factory=list)
    indicative_violations: list[ValidationResult] = Field(default_factory=list)
    needs_review: list[ValidationResult] = Field(default_factory=list)
    valid_checks: list[ValidationResult] = Field(default_factory=list)
    disclaimer: str = AGB_DISCLAIMER
    knowledge_base_version: str = ""

    @property
    def is_void(self) -> bool:
        return len(self.violations) > 0

    @property
    def has_indicative_violations(self) -> bool:
        return len(self.indicative_violations) > 0

    @property
    def requires_human_review(self) -> bool:
        return len(self.needs_review) > 0 or len(self.indicative_violations) > 0

    @property
    def overall_status(self) -> ComplianceStatus:
        if self.violations:
            return ComplianceStatus.VOID
        if self.indicative_violations:
            return ComplianceStatus.INDICATIVE_VIOLATION
        if self.needs_review:
            return ComplianceStatus.NEEDS_REVIEW
        return ComplianceStatus.VALID


class ContractCheckResult(BaseModel):
    """Aggregated results for an entire contract."""
    contract_text_excerpt: Optional[str] = None
    regime: Optional[Regime] = None
    total_clauses_checked: int = 0
    void_clauses: int = 0
    indicative_violation_clauses: int = 0
    needs_review_clauses: int = 0
    valid_clauses: int = 0
    clause_results: list[ClauseCheckResult] = Field(default_factory=list)
    summary_de: Optional[str] = None
    summary_en: Optional[str] = None
    disclaimer: str = AGB_DISCLAIMER
    knowledge_base_version: str = ""

    @property
    def has_violations(self) -> bool:
        return self.void_clauses > 0 or self.indicative_violation_clauses > 0


# ─── Input models for clause data extracted by the LLM ──────────────────────

class PriceClauseData(BaseModel):
    """Extracted data from a price-related clause (§ 309 Nr. 1)."""
    has_price_increase: bool = False
    increase_window_months: Optional[float] = None  # Months from contract until increase
    description: Optional[str] = None


class NachfristClauseData(BaseModel):
    """Extracted data from an extension-of-time clause (§ 309 Nr. 2)."""
    modifies_nachfrist: bool = False
    nachfrist_weeks: Optional[float] = None
    favors_user: bool = False
    description: Optional[str] = None


class SetOffClauseData(BaseModel):
    """Extracted data from a set-off clause (§ 309 Nr. 3)."""
    excludes_set_off: bool = False
    only_excludes_disputed: bool = False  # Permissible if True
    description: Optional[str] = None


class MahnungClauseData(BaseModel):
    """Extracted data from a Mahnung/Fristsetzung clause (§ 309 Nr. 4)."""
    dispenses_with_mahnung: bool = False
    dispenses_with_fristsetzung: bool = False
    description: Optional[str] = None


class LumpSumDamagesClauseData(BaseModel):
    """Extracted data from a lump-sum damages clause (§ 309 Nr. 5)."""
    has_lump_sum: bool = False
    lump_sum_percentage: Optional[float] = None  # As % of contract value
    lump_sum_amount: Optional[float] = None      # Fixed EUR amount
    excludes_proof_of_lower_damage: bool = False
    description: Optional[str] = None


class ContractualPenaltyClauseData(BaseModel):
    """Extracted data from a contractual penalty clause (§ 309 Nr. 6)."""
    has_penalty: bool = False
    applies_to_non_acceptance: bool = False
    applies_to_late_payment: bool = False
    description: Optional[str] = None


class LiabilityClauseData(BaseModel):
    """Extracted data from a liability clause (§ 309 Nr. 7)."""
    excludes_liability: bool = False
    limits_liability: bool = False
    excludes_personal_injury: bool = False        # life, body, health
    excludes_gross_negligence: bool = False
    excludes_intent: bool = False
    description: Optional[str] = None


class WarrantyClauseData(BaseModel):
    """Extracted data from a warranty/defect-rights clause (§ 309 Nr. 8a/8b)."""
    contract_type: ContractType = ContractType.UNKNOWN
    is_b2c: bool = True
    goods_condition: GoodsCondition = GoodsCondition.NEW
    is_used_goods: bool = False  # Deprecated: use goods_condition instead. Kept for backward compat.
    excludes_defect_claims: bool = False
    limits_to_third_party_warranty: bool = False
    limitation_period_months: Optional[float] = None
    notification_period_days: Optional[float] = None
    nacherfuellung_conditioned_on_payment: bool = False
    minderung_excluded: bool = False
    ruecktritt_excluded: bool = False
    nacherfuellung_costs_excluded: bool = False
    description: Optional[str] = None


class DurationClauseData(BaseModel):
    """Extracted data from a duration/termination clause (§ 309 Nr. 9)."""
    initial_term_months: Optional[float] = None
    tacit_extension_months: Optional[float] = None
    notice_period_months: Optional[float] = None
    is_dauerschuldverhältnis: bool = True
    description: Optional[str] = None


class PartySubstitutionClauseData(BaseModel):
    """Extracted data from a party substitution clause (§ 309 Nr. 10)."""
    allows_substitution: bool = False
    grants_withdrawal_right: bool = False
    description: Optional[str] = None


class AgentLiabilityClauseData(BaseModel):
    """Extracted data from an agent liability clause (§ 309 Nr. 11)."""
    imposes_agent_liability: bool = False
    exceeds_statutory_liability: bool = False
    description: Optional[str] = None


class ProofBurdenClauseData(BaseModel):
    """Extracted data from a proof burden clause (§ 309 Nr. 12)."""
    shifts_burden_to_counterparty: bool = False
    for_matters_in_users_sphere: bool = False
    has_confirmation_fiction: bool = False
    description: Optional[str] = None


class NoticeFormClauseData(BaseModel):
    """Extracted data from a form-of-notice clause (§ 309 Nr. 13)."""
    requires_form: bool = False
    requires_notarial_form: bool = False
    requires_registered_mail: bool = False
    requires_stricter_than_schriftform: bool = False
    description: Optional[str] = None


class DeemedReceiptClauseData(BaseModel):
    """Extracted data from a deemed-receipt clause (§ 309 Nr. 14)."""
    deems_receipt_of_user_declaration: bool = False
    deems_counterparty_declaration: bool = False
    description: Optional[str] = None


class AssignmentClauseData(BaseModel):
    """Extracted data from an assignment clause (§ 309 Nr. 15)."""
    excludes_assignment: bool = False
    restricts_assignment: bool = False
    applies_to_monetary_claims: bool = True
    description: Optional[str] = None


class RetentionClauseData(BaseModel):
    """Extracted data from a retention rights clause (§ 309 Nr. 16)."""
    excludes_retention_right: bool = False
    restricts_retention_right: bool = False
    imposes_advance_performance: bool = False
    advance_performance_without_security: bool = False
    description: Optional[str] = None


# ─── Required parameters per clause type ─────────────────────────────────────
# Maps prohibition IDs to the parameter keys that MUST be extractable for a
# deterministic check. If any required parameter is missing (None), the
# validator should return NEEDS_REVIEW rather than silently passing as VALID.

REQUIRED_PARAMETERS: dict[str, list[str]] = {
    "309_nr_1": ["has_price_increase", "increase_window_months"],
    "309_nr_2": ["modifies_nachfrist", "nachfrist_weeks"],
    "309_nr_3": ["excludes_set_off", "only_excludes_disputed"],
    "309_nr_4": ["dispenses_with_mahnung", "dispenses_with_fristsetzung"],
    "309_nr_5": ["has_lump_sum", "excludes_proof_of_lower_damage"],
    "309_nr_6": ["has_penalty", "applies_to_non_acceptance", "applies_to_late_payment"],
    "309_nr_7": ["excludes_liability", "excludes_personal_injury", "excludes_gross_negligence"],
    "309_nr_8a": ["contract_type", "is_b2c", "limitation_period_months", "goods_condition"],
    "309_nr_8b": ["contract_type", "excludes_defect_claims", "limitation_period_months"],
    "309_nr_9": ["initial_term_months", "tacit_extension_months", "notice_period_months"],
    "309_nr_10": ["allows_substitution", "grants_withdrawal_right"],
    "309_nr_11": ["imposes_agent_liability", "exceeds_statutory_liability"],
    "309_nr_12": ["shifts_burden_to_counterparty", "for_matters_in_users_sphere"],
    "309_nr_13": ["requires_form", "requires_stricter_than_schriftform"],
    "309_nr_14": ["deems_receipt_of_user_declaration", "deems_counterparty_declaration"],
    "309_nr_15": ["excludes_assignment", "applies_to_monetary_claims"],
    "309_nr_16": ["excludes_retention_right", "imposes_advance_performance"],
}
