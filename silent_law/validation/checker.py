# Copyright 2026 Jasper Michieka
# Licensed under the Apache License, Version 2.0
# See LICENSE file for details

"""
High-level orchestration: map extracted clause data to the right validators,
collect results, and build ClauseCheckResult / ContractCheckResult objects.

P1 Critical Fixes implemented here:
  - Confidence threshold enforcement (CONFIDENCE_THRESHOLD = 0.75, uncalibrated)
  - checks_performed auto-population from dispatch context
  - knowledge_base_version from prohibitions.json schema_version
  - AGB assumption disclaimer on every result
  - REQUIRED_PARAMETERS enforcement (missing required → NEEDS_REVIEW)
  - "soweit gesetzlich zulässig" detection note in verdict

Regime handling:
  - B2C_AGB: § 309 violations return VOID with substitution rules (default)
  - B2B: Same symbolic matching, but VOID → INDICATIVE_VIOLATION.
    Substitution rules omitted. § 307 balancing test note appended.
  - INDIVIDUAL: § 309 does not apply — skip validation entirely.
"""

import json
from pathlib import Path

from .models import (
    ValidationResult, ClauseCheckResult, ContractCheckResult,
    ComplianceStatus, ClauseType, Regime, ScopeClassification, GoodsCondition,
    PriceClauseData, NachfristClauseData, SetOffClauseData,
    MahnungClauseData, LumpSumDamagesClauseData, ContractualPenaltyClauseData,
    LiabilityClauseData, WarrantyClauseData, DurationClauseData,
    PartySubstitutionClauseData, AgentLiabilityClauseData, ProofBurdenClauseData,
    NoticeFormClauseData, DeemedReceiptClauseData, AssignmentClauseData,
    RetentionClauseData,
    CONFIDENCE_THRESHOLD, AGB_DISCLAIMER, REQUIRED_PARAMETERS,
)
from .validators import (
    check_309_nr_1, check_309_nr_2, check_309_nr_3, check_309_nr_4,
    check_309_nr_5, check_309_nr_6, check_309_nr_7, check_309_nr_8a,
    check_309_nr_8b, check_309_nr_9, check_309_nr_10, check_309_nr_11,
    check_309_nr_12, check_309_nr_13, check_309_nr_14, check_309_nr_15,
    check_309_nr_16,
)


# ─── Knowledge base version loading ─────────────────────────────────────────

_KB_DIR = Path(__file__).parent.parent / "knowledge"
_kb_version: str = ""


def _get_kb_version() -> str:
    """Load and cache the knowledge base version from prohibitions.json."""
    global _kb_version
    if not _kb_version:
        try:
            with open(_KB_DIR / "prohibitions.json", encoding="utf-8") as f:
                data = json.load(f)
                _kb_version = data.get("schema_version", "unknown")
        except (FileNotFoundError, json.JSONDecodeError):
            _kb_version = "unknown"
    return _kb_version


# ─── Prohibition ID → human-readable paragraph mapping ──────────────────────

_PROHIBITION_PARAGRAPHS = {
    "309_nr_1": "§ 309 Nr. 1 BGB",
    "309_nr_2": "§ 309 Nr. 2 BGB",
    "309_nr_3": "§ 309 Nr. 3 BGB",
    "309_nr_4": "§ 309 Nr. 4 BGB",
    "309_nr_5": "§ 309 Nr. 5 BGB",
    "309_nr_6": "§ 309 Nr. 6 BGB",
    "309_nr_7": "§ 309 Nr. 7 BGB",
    "309_nr_8a": "§ 309 Nr. 8a BGB",
    "309_nr_8b": "§ 309 Nr. 8b BGB",
    "309_nr_9": "§ 309 Nr. 9 BGB",
    "309_nr_10": "§ 309 Nr. 10 BGB",
    "309_nr_11": "§ 309 Nr. 11 BGB",
    "309_nr_12": "§ 309 Nr. 12 BGB",
    "309_nr_13": "§ 309 Nr. 13 BGB",
    "309_nr_14": "§ 309 Nr. 14 BGB",
    "309_nr_15": "§ 309 Nr. 15 BGB",
    "309_nr_16": "§ 309 Nr. 16 BGB",
}


# Statutory descriptions for out-of-scope routing
_SCOPE_DESCRIPTIONS = {
    ScopeClassification.OUT_OF_SCOPE_305c: {
        "paragraph": "§ 305c BGB",
        "note_de": (
            "Diese Klausel fällt nicht unter § 309 BGB, sondern wirft Fragen nach "
            "§ 305c BGB (überraschende Klausel) auf. § 305c BGB bestimmt, dass "
            "überraschende Bestimmungen in AGB nicht Vertragsbestandteil werden."
        ),
        "note_en": (
            "This clause does not fall under § 309 BGB. It raises issues under "
            "§ 305c BGB (surprising clause). Under § 305c, surprising provisions "
            "in AGB do not become part of the contract."
        ),
    },
    ScopeClassification.OUT_OF_SCOPE_307: {
        "paragraph": "§ 307 BGB",
        "note_de": (
            "Diese Klausel fällt nicht unter § 309 BGB, sondern unter die allgemeine "
            "Inhaltskontrolle nach § 307 BGB (Verstoß gegen Treu und Glauben / "
            "unangemessene Benachteiligung). Eine § 307 BGB-Abwägung ist erforderlich."
        ),
        "note_en": (
            "This clause does not fall under § 309 BGB. It raises issues under "
            "§ 307 BGB (general fairness control / unreasonable disadvantage). "
            "A § 307 BGB balancing test is required."
        ),
    },
    ScopeClassification.OUT_OF_SCOPE_308: {
        "paragraph": "§ 308 BGB",
        "note_de": (
            "Diese Klausel fällt nicht unter § 309 BGB, sondern unter § 308 BGB "
            "(Klauselverbote mit Wertungsmöglichkeit — grey list). Eine Einzelfallprüfung "
            "unter § 308 BGB ist erforderlich."
        ),
        "note_en": (
            "This clause does not fall under § 309 BGB. It falls under § 308 BGB "
            "(grey list — prohibitions subject to evaluative judgment). "
            "A case-by-case assessment under § 308 BGB is required."
        ),
    },
}


# ─── "Soweit gesetzlich zulässig" detection ──────────────────────────────────

_SOWEIT_PATTERNS = [
    "soweit gesetzlich zulässig",
    "soweit rechtlich zulässig",
    "im gesetzlich zulässigen rahmen",
    "to the extent permitted by law",
    "to the extent legally permissible",
]

_SOWEIT_NOTE = (
    "Savings clause ('soweit gesetzlich zulässig' / to the extent permitted by law) "
    "detected in clause text. This does NOT cure a § 309 BGB violation — the void "
    "part falls away per § 306 BGB, the remainder of the contract remains intact."
)


def _detect_soweit_clause(clause_text: str) -> bool:
    """Detect 'soweit gesetzlich zulässig' savings clause patterns."""
    text_lower = clause_text.lower()
    return any(pattern in text_lower for pattern in _SOWEIT_PATTERNS)


def _flatten(results: ValidationResult | list[ValidationResult]) -> list[ValidationResult]:
    if isinstance(results, list):
        return results
    return [results]


def _convert_void_to_indicative(vr: ValidationResult) -> ValidationResult:
    """Convert a B2C VOID result to a B2B INDICATIVE_VIOLATION result.

    Same prohibition match, but:
    - Status changes to INDICATIVE_VIOLATION
    - Substitution rules removed (voidness not determined in B2B)
    - § 307 balancing test note appended
    """
    b2b_note_en = (
        f"B2B context: {vr.paragraph} matched (indicative effect / Indizwirkung "
        f"under § 310 Abs. 1 BGB). A § 307 BGB balancing test is required "
        f"to determine voidness in a B2B context."
    )

    return ValidationResult(
        status=ComplianceStatus.INDICATIVE_VIOLATION,
        prohibition_id=vr.prohibition_id,
        paragraph=vr.paragraph,
        sub_provision_id=vr.sub_provision_id,
        clause_text=vr.clause_text,
        reason_de=vr.reason_de,
        reason_en=vr.reason_en,
        extracted_value=vr.extracted_value,
        threshold_applied=vr.threshold_applied,
        # B2B: no substitution rules (voidness not determined)
        substitution_rule=None,
        substitution_effect_de=None,
        substitution_effect_en=None,
        severity=vr.severity,
        needs_review_reason=b2b_note_en,
        confidence=vr.confidence,
        extraction_confidence=vr.extraction_confidence,
        verdict_confidence=vr.verdict_confidence,
        checks_performed=vr.checks_performed,
    )


def check_clause_with_data(
    clause_text: str,
    extracted_data: dict,
    clause_type: ClauseType | None = None,
    clause_index: int | None = None,
    regime: Regime = Regime.B2C_AGB,
    extraction_confidence: float | None = None,
) -> ClauseCheckResult:
    """
    Run all applicable validators against a clause given pre-extracted structured data.

    extracted_data is a dict mapping prohibition IDs to Pydantic model instances
    or dicts that will be coerced into the appropriate model.

    Special key "review_notes" (list[dict]) is supported for multi-violation clauses:
    each entry produces a NEEDS_REVIEW result for elements outside § 309 scope.
    Format: [{"note": "...", "statutory_pointer": "§ 307 BGB", "confidence": 0.5}]

    extraction_confidence: LLM's self-assessed confidence in its extraction (0.0-1.0).
    If below CONFIDENCE_THRESHOLD (0.75, uncalibrated), returns NEEDS_REVIEW.

    Regime handling:
      - B2C_AGB (default): VOID results with substitution rules
      - B2B: VOID → INDICATIVE_VIOLATION, no substitution, § 307 note
      - INDIVIDUAL: skip validation entirely

    Example:
        check_clause_with_data(
            clause_text="Mängelansprüche verjähren in 6 Monaten.",
            extracted_data={
                "309_nr_8a": WarrantyClauseData(
                    contract_type=ContractType.KAUFVERTRAG,
                    is_b2c=True,
                    limitation_period_months=6
                )
            },
            regime=Regime.B2C_AGB,
        )
    """
    kb_version = _get_kb_version()

    result = ClauseCheckResult(
        clause_text=clause_text,
        clause_type=clause_type,
        clause_index=clause_index,
        regime=regime,
        knowledge_base_version=kb_version,
    )

    # ── P1 Fix 1h: Confidence threshold enforcement ──────────────────────
    # If extraction confidence is below threshold, route to NEEDS_REVIEW
    if extraction_confidence is not None and extraction_confidence < CONFIDENCE_THRESHOLD:
        result.needs_review.append(ValidationResult(
            status=ComplianceStatus.NEEDS_REVIEW,
            clause_text=clause_text,
            needs_review_reason=(
                f"Extraction confidence ({extraction_confidence:.2f}) is below threshold "
                f"({CONFIDENCE_THRESHOLD}). The LLM's clause classification or parameter "
                f"extraction may be unreliable. Manual review recommended. "
                f"Note: threshold is provisional and uncalibrated."
            ),
            confidence=extraction_confidence,
            extraction_confidence=extraction_confidence,
            verdict_confidence=extraction_confidence,
            checks_performed=["extraction_confidence_check"],
        ))
        return result

    # INDIVIDUAL contracts: § 309 does not apply to individually negotiated terms
    if regime == Regime.INDIVIDUAL:
        result.needs_review.append(ValidationResult(
            status=ComplianceStatus.NEEDS_REVIEW,
            clause_text=clause_text,
            needs_review_reason=(
                "§ 309 BGB applies only to AGB (general terms and conditions), "
                "not to individually negotiated contract terms (§ 305 Abs. 1 BGB). "
                "No automated compliance check performed."
            ),
            confidence=1.0,
            checks_performed=["regime_check"],
        ))
        return result

    # ── Pre-routing classifier ───────────────────────────────────────────
    scope_data = extracted_data.get("scope_classification")
    if isinstance(scope_data, dict):
        scope_str = scope_data.get("scope", "IN_SCOPE_309")
        scope_confidence = scope_data.get("confidence", 0.5)
        scope_reasoning = scope_data.get("reasoning", "")
        scope_pointers = scope_data.get("statutory_pointers", [])

        try:
            scope = ScopeClassification(scope_str)
        except ValueError:
            scope = ScopeClassification.IN_SCOPE_309

        # Out-of-scope clauses: return NEEDS_REVIEW with correct statutory pointer
        if scope in _SCOPE_DESCRIPTIONS:
            desc = _SCOPE_DESCRIPTIONS[scope]
            pointer_str = ", ".join(scope_pointers) if scope_pointers else desc["paragraph"]
            result.needs_review.append(ValidationResult(
                status=ComplianceStatus.NEEDS_REVIEW,
                clause_text=clause_text,
                paragraph=desc["paragraph"],
                reason_de=desc["note_de"],
                reason_en=desc["note_en"],
                needs_review_reason=(
                    f"Pre-routing classifier: {scope.value}. {desc['note_en']} "
                    f"Relevant provisions: {pointer_str}. "
                    f"Reasoning: {scope_reasoning}"
                ),
                confidence=scope_confidence,
                checks_performed=["pre_routing_scope_classification"],
            ))
            # Process any review_notes but skip § 309 validators
            review_notes = extracted_data.get("review_notes", [])
            if isinstance(review_notes, list):
                for note in review_notes:
                    if isinstance(note, dict):
                        result.needs_review.append(ValidationResult(
                            status=ComplianceStatus.NEEDS_REVIEW,
                            clause_text=clause_text,
                            paragraph=note.get("statutory_pointer"),
                            needs_review_reason=note.get("note", "Manual review required."),
                            confidence=note.get("confidence", 0.5),
                        ))
            return result

        # AMBIGUOUS: proceed to § 309 engine but note the ambiguity
        if scope == ScopeClassification.AMBIGUOUS:
            result.needs_review.append(ValidationResult(
                status=ComplianceStatus.NEEDS_REVIEW,
                clause_text=clause_text,
                paragraph=scope_data.get("closest_309_prohibition"),
                needs_review_reason=(
                    f"Pre-routing classifier: AMBIGUOUS. This clause may raise issues "
                    f"under both § 309 BGB and other provisions "
                    f"({', '.join(scope_pointers) if scope_pointers else '§ 307 BGB'}). "
                    f"§ 309 symbolic engine results below should be evaluated with "
                    f"reduced confidence. Reasoning: {scope_reasoning}"
                ),
                confidence=scope_confidence,
                checks_performed=["pre_routing_scope_classification"],
            ))
        # IN_SCOPE_309: fall through to normal § 309 validation

    # ── "Soweit gesetzlich zulässig" detection ────────────────────────────
    has_soweit = _detect_soweit_clause(clause_text)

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
        if key in ("review_notes", "scope_classification"):
            continue
        if key not in dispatch:
            continue
        validator_fn, model_class = dispatch[key]

        # REQUIRED_PARAMETERS enforcement: check for missing required keys
        if key in REQUIRED_PARAMETERS and isinstance(data_value, dict):
            missing = [p for p in REQUIRED_PARAMETERS[key] if data_value.get(p) is None]
            if missing:
                result.needs_review.append(ValidationResult(
                    status=ComplianceStatus.NEEDS_REVIEW,
                    prohibition_id=key,
                    paragraph=_PROHIBITION_PARAGRAPHS.get(key),
                    clause_text=clause_text,
                    needs_review_reason=(
                        f"Missing required parameters for {_PROHIBITION_PARAGRAPHS.get(key, key)}: "
                        f"{', '.join(missing)}. Cannot perform deterministic check without these values. "
                        f"Manual review required."
                    ),
                    confidence=0.4,
                    extraction_confidence=extraction_confidence,
                    verdict_confidence=extraction_confidence,
                    checks_performed=[f"{key}_required_params_missing: {', '.join(missing)}"],
                ))
                continue

        # Coerce dict → model if needed
        if isinstance(data_value, dict):
            try:
                data_value = model_class(**data_value)
            except Exception:
                result.needs_review.append(ValidationResult(
                    status=ComplianceStatus.NEEDS_REVIEW,
                    prohibition_id=key,
                    paragraph=_PROHIBITION_PARAGRAPHS.get(key),
                    clause_text=clause_text,
                    needs_review_reason=(
                        f"Could not parse extracted data for {key}. "
                        f"Data coercion to {model_class.__name__} failed. Manual review required."
                    ),
                    confidence=0.3,
                    extraction_confidence=extraction_confidence,
                    verdict_confidence=extraction_confidence,
                    checks_performed=[f"{key}_data_coercion_failed"],
                ))
                continue

        validation_results = _flatten(validator_fn(data_value, clause_text))

        # ── P1 Fix: Auto-populate checks_performed ──────────────────
        paragraph = _PROHIBITION_PARAGRAPHS.get(key, key)
        for vr in validation_results:
            # Add prohibition context to checks_performed if not already set
            if not vr.checks_performed:
                vr.checks_performed = [key]

            # Populate verdict_confidence from extraction_confidence.
            # For Tier 1 (deterministic rules), rule match is certain —
            # the only uncertainty source is extraction quality.
            if extraction_confidence is not None:
                vr.extraction_confidence = extraction_confidence
                vr.verdict_confidence = extraction_confidence

            # P1 Fix 1f: Annotate if "soweit gesetzlich zulässig" detected
            if has_soweit and vr.status == ComplianceStatus.VOID:
                if vr.reason_en:
                    vr.reason_en = vr.reason_en + " " + _SOWEIT_NOTE
                else:
                    vr.reason_en = _SOWEIT_NOTE

            if vr.status == ComplianceStatus.VOID:
                if regime == Regime.B2B:
                    # B2B: same symbolic match → INDICATIVE_VIOLATION
                    result.indicative_violations.append(
                        _convert_void_to_indicative(vr)
                    )
                else:
                    # B2C_AGB: direct prohibition → VOID
                    result.violations.append(vr)
            elif vr.status == ComplianceStatus.NEEDS_REVIEW:
                result.needs_review.append(vr)
            else:
                result.valid_checks.append(vr)

    # Process review_notes for multi-violation clause elements
    review_notes = extracted_data.get("review_notes", [])
    if isinstance(review_notes, list):
        for note in review_notes:
            if isinstance(note, dict):
                result.needs_review.append(ValidationResult(
                    status=ComplianceStatus.NEEDS_REVIEW,
                    clause_text=clause_text,
                    paragraph=note.get("statutory_pointer"),
                    needs_review_reason=note.get("note", "Manual review required."),
                    confidence=note.get("confidence", 0.5),
                    checks_performed=["multi_violation_review_note"],
                ))

    return result


def aggregate_results(
    clause_results: list[ClauseCheckResult],
    regime: Regime = Regime.B2C_AGB,
) -> ContractCheckResult:
    """Aggregate a list of clause results into a contract-level result."""
    void_n = sum(1 for cr in clause_results if cr.is_void)
    indicative_n = sum(1 for cr in clause_results
                       if not cr.is_void and cr.has_indicative_violations)
    review_n = sum(1 for cr in clause_results
                   if not cr.is_void and not cr.has_indicative_violations
                   and cr.requires_human_review)
    valid_n = len(clause_results) - void_n - indicative_n - review_n

    kb_version = _get_kb_version()

    return ContractCheckResult(
        regime=regime,
        total_clauses_checked=len(clause_results),
        void_clauses=void_n,
        indicative_violation_clauses=indicative_n,
        needs_review_clauses=review_n,
        valid_clauses=valid_n,
        clause_results=clause_results,
        knowledge_base_version=kb_version,
    )
