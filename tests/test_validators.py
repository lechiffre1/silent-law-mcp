"""
Core validation tests for Silent Law § 309 BGB checker.

Tests the deterministic validation layer (Station 3) — same input must always
produce same output.
"""

import pytest
from silent_law.validation.models import (
    ComplianceStatus, ContractType, Regime, GoodsCondition,
    WarrantyClauseData, LumpSumDamagesClauseData,
    CONFIDENCE_THRESHOLD,
)
from silent_law.validation.validators import check_309_nr_5, check_309_nr_8a
from silent_law.validation.checker import check_clause_with_data


# ─── Warranty tests (§ 309 Nr. 8a) ──────────────────────────────────────────


class TestWarrantyNewGoods:
    """§ 309 Nr. 8a lit. ff — limitation period for new goods (B2C: 24 months)."""

    def test_warranty_void_new_goods(self):
        """6-month warranty on new goods → VOID (minimum 24 months B2C)."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            goods_condition=GoodsCondition.NEW,
            limitation_period_months=6.0,
        )
        results = check_309_nr_8a(data, "Mängelansprüche verjähren in 6 Monaten.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) >= 1
        vr = void_results[0]
        assert vr.prohibition_id == "309_nr_8a"
        assert vr.substitution_rule is not None
        assert "438" in (vr.substitution_rule or "")

    def test_warranty_valid_new_goods(self):
        """24-month warranty on new goods → VALID."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            goods_condition=GoodsCondition.NEW,
            limitation_period_months=24.0,
        )
        results = check_309_nr_8a(data, "Mängelansprüche verjähren in 24 Monaten.")
        assert all(r.status == ComplianceStatus.VALID for r in results)
        # VALID results should have checks_performed populated
        assert any(r.checks_performed for r in results)


class TestWarrantyUsedGoods:
    """§ 309 Nr. 8a lit. ff — limitation period for used goods (B2C: 12 months)."""

    def test_warranty_void_used_goods(self):
        """6-month warranty on used goods → VOID (minimum 12 months B2C)."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            goods_condition=GoodsCondition.USED,
            limitation_period_months=6.0,
        )
        results = check_309_nr_8a(data, "Gewährleistung für gebrauchte Waren: 6 Monate.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) >= 1

    def test_warranty_valid_used_goods(self):
        """12-month warranty on used goods → VALID."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            goods_condition=GoodsCondition.USED,
            limitation_period_months=12.0,
        )
        results = check_309_nr_8a(data, "Gewährleistung für gebrauchte Waren: 12 Monate.")
        assert all(r.status == ComplianceStatus.VALID for r in results)


# ─── Confidence threshold tests ─────────────────────────────────────────────


class TestConfidenceThreshold:
    """Low extraction confidence → NEEDS_REVIEW regardless of clause content."""

    def test_low_confidence_needs_review(self):
        """Extraction confidence 0.5 (below 0.75 threshold) → NEEDS_REVIEW."""
        result = check_clause_with_data(
            clause_text="Mängelansprüche verjähren in 6 Monaten.",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6,
                }
            },
            extraction_confidence=0.5,
        )
        # Should short-circuit to NEEDS_REVIEW, not reach validators
        assert result.overall_status == ComplianceStatus.NEEDS_REVIEW
        assert len(result.violations) == 0
        assert len(result.needs_review) >= 1
        assert "confidence" in result.needs_review[0].needs_review_reason.lower()


# ─── B2B regime tests ────────────────────────────────────────────────────────


class TestB2BRegime:
    """B2B regime: same violation → INDICATIVE_VIOLATION instead of VOID."""

    def test_b2b_indicative_violation(self):
        """Warranty violation in B2B → INDICATIVE_VIOLATION, not VOID."""
        result = check_clause_with_data(
            clause_text="Mängelansprüche verjähren in 6 Monaten.",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6,
                }
            },
            regime=Regime.B2B,
        )
        assert result.overall_status == ComplianceStatus.INDICATIVE_VIOLATION
        assert len(result.violations) == 0
        assert len(result.indicative_violations) >= 1
        iv = result.indicative_violations[0]
        assert "307" in (iv.needs_review_reason or "")  # § 307 balancing test note


# ─── Missing required parameter tests ───────────────────────────────────────


class TestMissingParameters:
    """Missing required extraction parameters → NEEDS_REVIEW."""

    def test_missing_required_parameter(self):
        """Warranty clause missing limitation_period_months → NEEDS_REVIEW."""
        result = check_clause_with_data(
            clause_text="Die Gewährleistungsfrist beträgt eine kurze Zeit.",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": None,
                }
            },
        )
        assert result.overall_status == ComplianceStatus.NEEDS_REVIEW
        assert len(result.needs_review) >= 1
        assert any("missing" in nr.needs_review_reason.lower()
                    for nr in result.needs_review
                    if nr.needs_review_reason)


# ─── Penalty clause tests (§ 309 Nr. 5b) ────────────────────────────────────


class TestPenaltyClause:
    """§ 309 Nr. 5b — lump-sum damages excluding proof of lower damage."""

    def test_penalty_clause_void(self):
        """Penalty clause excluding proof of lower damage → VOID under § 309 Nr. 5b."""
        data = LumpSumDamagesClauseData(
            has_lump_sum=True,
            excludes_proof_of_lower_damage=True,
        )
        result = check_309_nr_5(data, "Schadensersatzpauschale: 500 EUR. Der Nachweis eines geringeren Schadens ist ausgeschlossen.")
        assert result.status == ComplianceStatus.VOID
        assert result.sub_provision_id == "309_nr_5b"
        assert result.substitution_rule is not None


# ─── Audit trail tests ──────────────────────────────────────────────────────


class TestAuditTrail:
    """Audit trail: checks_performed populated for all verdict types."""

    def test_valid_clause_has_checks_performed(self):
        """A VALID result should have a non-empty checks_performed list."""
        result = check_clause_with_data(
            clause_text="Mängelansprüche verjähren in 24 Monaten.",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 24,
                }
            },
        )
        assert result.overall_status == ComplianceStatus.VALID
        assert len(result.valid_checks) >= 1
        assert any(vc.checks_performed for vc in result.valid_checks)


# ─── verdict_confidence tests ────────────────────────────────────────────────


class TestVerdictConfidence:
    """verdict_confidence should be populated when extraction_confidence is provided."""

    def test_verdict_confidence_populated(self):
        """After validation with extraction_confidence, verdict_confidence should not be None."""
        result = check_clause_with_data(
            clause_text="Mängelansprüche verjähren in 6 Monaten.",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6,
                }
            },
            extraction_confidence=0.9,
        )
        # Collect all validation results across all categories
        all_results = (
            result.violations
            + result.indicative_violations
            + result.needs_review
            + result.valid_checks
        )
        assert len(all_results) >= 1
        for vr in all_results:
            assert vr.verdict_confidence is not None
            assert vr.verdict_confidence == 0.9
