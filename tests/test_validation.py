"""
Unit tests for § 309 BGB deterministic validators.

Each test covers:
1. A clear VOID case (violation detected)
2. A clear VALID case (no violation)
3. Edge cases and NEEDS_REVIEW scenarios where applicable

Naming convention: test_<prohibition>_<scenario>
"""

import pytest
from silent_law.validation.models import ComplianceStatus, ContractType, Regime, GoodsCondition
from silent_law.validation.validators import (
    check_309_nr_1, check_309_nr_2, check_309_nr_3, check_309_nr_4,
    check_309_nr_5, check_309_nr_6, check_309_nr_7, check_309_nr_8a,
    check_309_nr_8b, check_309_nr_9, check_309_nr_10, check_309_nr_11,
    check_309_nr_12, check_309_nr_13, check_309_nr_14, check_309_nr_15,
    check_309_nr_16,
)
from silent_law.validation.models import (
    PriceClauseData, NachfristClauseData, SetOffClauseData,
    MahnungClauseData, LumpSumDamagesClauseData, ContractualPenaltyClauseData,
    LiabilityClauseData, WarrantyClauseData, DurationClauseData,
    PartySubstitutionClauseData, AgentLiabilityClauseData, ProofBurdenClauseData,
    NoticeFormClauseData, DeemedReceiptClauseData, AssignmentClauseData,
    RetentionClauseData,
)
from silent_law.validation.checker import check_clause_with_data, aggregate_results


# ─── § 309 Nr. 1 — Kurzfristige Preiserhöhungen ─────────────────────────────

class TestNr1PriceIncrease:
    CLAUSE_VOID = "Der Preis kann vom Anbieter innerhalb von 2 Monaten nach Vertragsschluss angepasst werden."
    CLAUSE_VALID = "Preisanpassungen werden dem Kunden mindestens 4 Monate vor Wirksamkeit schriftlich mitgeteilt."
    CLAUSE_NO_INCREASE = "Der vereinbarte Kaufpreis ist fix und kann nicht einseitig geändert werden."

    def test_void_price_increase_within_2_months(self):
        data = PriceClauseData(has_price_increase=True, increase_window_months=2.0)
        result = check_309_nr_1(data, self.CLAUSE_VOID)
        assert result.status == ComplianceStatus.VOID
        assert result.prohibition_id == "309_nr_1"
        assert result.paragraph == "§ 309 Nr. 1 BGB"
        assert result.severity == "HIGH"
        assert result.substitution_rule is not None
        assert "2" in result.reason_en  # mentions the 2 months
        assert "4" in result.reason_en  # mentions the 4-month threshold

    def test_void_price_increase_within_1_month(self):
        data = PriceClauseData(has_price_increase=True, increase_window_months=1.0)
        result = check_309_nr_1(data, self.CLAUSE_VOID)
        assert result.status == ComplianceStatus.VOID

    def test_void_price_increase_within_3_months(self):
        data = PriceClauseData(has_price_increase=True, increase_window_months=3.9)
        result = check_309_nr_1(data, self.CLAUSE_VOID)
        assert result.status == ComplianceStatus.VOID

    def test_valid_price_increase_after_4_months(self):
        data = PriceClauseData(has_price_increase=True, increase_window_months=4.0)
        result = check_309_nr_1(data, self.CLAUSE_VALID)
        assert result.status == ComplianceStatus.VALID

    def test_valid_price_increase_after_6_months(self):
        data = PriceClauseData(has_price_increase=True, increase_window_months=6.0)
        result = check_309_nr_1(data, self.CLAUSE_VALID)
        assert result.status == ComplianceStatus.VALID

    def test_valid_no_price_increase(self):
        data = PriceClauseData(has_price_increase=False)
        result = check_309_nr_1(data, self.CLAUSE_NO_INCREASE)
        assert result.status == ComplianceStatus.VALID

    def test_needs_review_missing_window(self):
        data = PriceClauseData(has_price_increase=True, increase_window_months=None)
        result = check_309_nr_1(data, "Preiserhöhungen sind möglich.")
        assert result.status == ComplianceStatus.NEEDS_REVIEW
        assert result.needs_review_reason is not None


# ─── § 309 Nr. 2 — Nachfrist ─────────────────────────────────────────────────

class TestNr2Nachfrist:
    def test_void_extremely_long_nachfrist(self):
        data = NachfristClauseData(modifies_nachfrist=True, nachfrist_weeks=12.0)
        result = check_309_nr_2(data, "Dem Verwender wird eine Nachfrist von 12 Wochen gewährt.")
        assert result.status == ComplianceStatus.VOID
        assert "§ 309 Nr. 2 BGB" in result.paragraph

    def test_needs_review_borderline(self):
        data = NachfristClauseData(modifies_nachfrist=True, nachfrist_weeks=6.0)
        result = check_309_nr_2(data, "Nachfrist: 6 Wochen.")
        assert result.status == ComplianceStatus.NEEDS_REVIEW

    def test_valid_short_nachfrist(self):
        data = NachfristClauseData(modifies_nachfrist=True, nachfrist_weeks=2.0)
        result = check_309_nr_2(data, "Nachfrist: 2 Wochen.")
        assert result.status == ComplianceStatus.VALID

    def test_valid_no_modification(self):
        data = NachfristClauseData(modifies_nachfrist=False)
        result = check_309_nr_2(data, "Lieferung erfolgt innerhalb von 5 Werktagen.")
        assert result.status == ComplianceStatus.VALID


# ─── § 309 Nr. 3 — Aufrechnungsverbot ───────────────────────────────────────

class TestNr3SetOff:
    CLAUSE_VOID = "Der Kunde ist nicht berechtigt, mit eigenen Forderungen gegen Forderungen des Anbieters aufzurechnen."
    CLAUSE_PERMISSIBLE = "Die Aufrechnung ist ausgeschlossen, es sei denn, die Gegenforderung ist unbestritten oder rechtskräftig festgestellt."

    def test_void_broad_set_off_exclusion(self):
        data = SetOffClauseData(excludes_set_off=True, only_excludes_disputed=False)
        result = check_309_nr_3(data, self.CLAUSE_VOID)
        assert result.status == ComplianceStatus.VOID
        assert result.paragraph == "§ 309 Nr. 3 BGB"
        assert result.substitution_rule is not None

    def test_valid_permissible_set_off_exclusion(self):
        """Excluding set-off for disputed claims is permissible."""
        data = SetOffClauseData(excludes_set_off=True, only_excludes_disputed=True)
        result = check_309_nr_3(data, self.CLAUSE_PERMISSIBLE)
        assert result.status == ComplianceStatus.VALID

    def test_valid_no_set_off_clause(self):
        data = SetOffClauseData(excludes_set_off=False)
        result = check_309_nr_3(data, "Zahlung innerhalb von 14 Tagen netto.")
        assert result.status == ComplianceStatus.VALID


# ─── § 309 Nr. 4 — Mahnung, Fristsetzung ────────────────────────────────────

class TestNr4Mahnung:
    def test_void_mahnung_dispensed(self):
        data = MahnungClauseData(dispenses_with_mahnung=True, dispenses_with_fristsetzung=False)
        result = check_309_nr_4(data, "Ohne Mahnung tritt der Kunde automatisch in Verzug.")
        assert result.status == ComplianceStatus.VOID
        assert "Mahnung" in result.reason_de

    def test_void_fristsetzung_dispensed(self):
        data = MahnungClauseData(dispenses_with_mahnung=False, dispenses_with_fristsetzung=True)
        result = check_309_nr_4(data, "Eine Fristsetzung ist für den Rücktritt entbehrlich.")
        assert result.status == ComplianceStatus.VOID

    def test_void_both_dispensed(self):
        data = MahnungClauseData(dispenses_with_mahnung=True, dispenses_with_fristsetzung=True)
        result = check_309_nr_4(data, "Mahnung und Fristsetzung sind entbehrlich.")
        assert result.status == ComplianceStatus.VOID

    def test_valid_standard_clause(self):
        data = MahnungClauseData(dispenses_with_mahnung=False, dispenses_with_fristsetzung=False)
        result = check_309_nr_4(data, "Bei Zahlungsverzug werden Mahngebühren erhoben.")
        assert result.status == ComplianceStatus.VALID


# ─── § 309 Nr. 5 — Pauschalisierung von Schadensersatz ──────────────────────

class TestNr5LumpSumDamages:
    def test_void_excludes_proof_of_lower_damage(self):
        data = LumpSumDamagesClauseData(
            has_lump_sum=True,
            lump_sum_percentage=15.0,
            excludes_proof_of_lower_damage=True,
        )
        result = check_309_nr_5(data, "Schadensersatz pauschal 15%, Gegenbeweis ausgeschlossen.")
        assert result.status == ComplianceStatus.VOID
        assert result.sub_provision_id == "309_nr_5b"

    def test_void_excessive_lump_sum(self):
        data = LumpSumDamagesClauseData(
            has_lump_sum=True,
            lump_sum_percentage=20.0,
            excludes_proof_of_lower_damage=False,
        )
        result = check_309_nr_5(data, "Bei Stornierung: Schadensersatz 20% des Vertragswertes.")
        assert result.status == ComplianceStatus.VOID
        assert result.sub_provision_id == "309_nr_5a"

    def test_valid_no_lump_sum(self):
        data = LumpSumDamagesClauseData(has_lump_sum=False)
        result = check_309_nr_5(data, "Schadensersatz nach den gesetzlichen Vorschriften.")
        assert result.status == ComplianceStatus.VALID

    def test_needs_review_unknown_amount(self):
        data = LumpSumDamagesClauseData(has_lump_sum=True)
        result = check_309_nr_5(data, "Es wird eine Schadensersatzpauschale erhoben.")
        assert result.status == ComplianceStatus.NEEDS_REVIEW


# ─── § 309 Nr. 6 — Vertragsstrafe ───────────────────────────────────────────

class TestNr6ContractualPenalty:
    def test_void_penalty_for_late_payment(self):
        data = ContractualPenaltyClauseData(
            has_penalty=True,
            applies_to_non_acceptance=False,
            applies_to_late_payment=True,
        )
        result = check_309_nr_6(data, "Bei Zahlungsverzug wird eine Vertragsstrafe von 500 EUR fällig.")
        assert result.status == ComplianceStatus.VOID
        assert "Zahlungsverzug" in result.reason_de

    def test_void_penalty_for_non_acceptance(self):
        data = ContractualPenaltyClauseData(
            has_penalty=True,
            applies_to_non_acceptance=True,
            applies_to_late_payment=False,
        )
        result = check_309_nr_6(data, "Bei Nichtannahme der Ware: Vertragsstrafe 300 EUR.")
        assert result.status == ComplianceStatus.VOID

    def test_valid_no_penalty(self):
        data = ContractualPenaltyClauseData(has_penalty=False)
        result = check_309_nr_6(data, "Verzugszinsen nach § 288 BGB.")
        assert result.status == ComplianceStatus.VALID


# ─── § 309 Nr. 7 — Haftungsausschluss ───────────────────────────────────────

class TestNr7Liability:
    CLAUSE_VOID_FULL = "Jegliche Haftung des Anbieters ist ausgeschlossen."
    CLAUSE_VOID_PERSONAL = "Der Anbieter haftet nicht für Personenschäden."
    CLAUSE_VOID_GROSS = "Eine Haftung für grobe Fahrlässigkeit ist ausgeschlossen."

    def test_void_personal_injury_exclusion(self):
        data = LiabilityClauseData(
            excludes_liability=True,
            excludes_personal_injury=True,
        )
        results = check_309_nr_7(data, self.CLAUSE_VOID_PERSONAL)
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) >= 1
        assert any(r.sub_provision_id == "309_nr_7a" for r in void_results)
        assert all(r.severity == "HIGH" for r in void_results)

    def test_void_gross_negligence_exclusion(self):
        data = LiabilityClauseData(
            excludes_liability=True,
            excludes_gross_negligence=True,
        )
        results = check_309_nr_7(data, self.CLAUSE_VOID_GROSS)
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert any(r.sub_provision_id == "309_nr_7b" for r in void_results)

    def test_void_both_violations(self):
        data = LiabilityClauseData(
            excludes_liability=True,
            excludes_personal_injury=True,
            excludes_gross_negligence=True,
            excludes_intent=True,
        )
        results = check_309_nr_7(data, self.CLAUSE_VOID_FULL)
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) == 2  # 7a and 7b

    def test_valid_simple_negligence_exclusion(self):
        """Excluding liability for simple negligence (leichte Fahrlässigkeit) is permissible."""
        data = LiabilityClauseData(
            limits_liability=True,
            excludes_personal_injury=False,
            excludes_gross_negligence=False,
            excludes_intent=False,
        )
        results = check_309_nr_7(data, "Haftung für einfache Fahrlässigkeit ist ausgeschlossen.")
        # This should be VALID — simple negligence exclusion is permissible
        statuses = [r.status for r in results]
        assert ComplianceStatus.VOID not in statuses

    def test_valid_no_exclusion(self):
        data = LiabilityClauseData(excludes_liability=False, limits_liability=False)
        results = check_309_nr_7(data, "Haftung gemäß gesetzlichen Vorschriften.")
        assert all(r.status == ComplianceStatus.VALID for r in results)

    def test_needs_review_broad_clause(self):
        data = LiabilityClauseData(excludes_liability=True, limits_liability=False)
        results = check_309_nr_7(data, self.CLAUSE_VOID_FULL)
        statuses = [r.status for r in results]
        # Broad exclusion without specifics → NEEDS_REVIEW
        assert ComplianceStatus.NEEDS_REVIEW in statuses


# ─── § 309 Nr. 8a — Mängelrechte bei Kaufverträgen (THE KEY TEST) ────────────

class TestNr8aWarranty:
    """
    These tests validate the core thesis: detecting warranty period violations
    that playbook-based tools miss.

    A 6-month warranty clause in a B2C sales contract is VOID under § 309 Nr. 8a.
    The statutory 24-month period (§ 438 Abs. 1 Nr. 3 BGB) applies instead.
    """

    CLAUSE_VOID_6M = (
        "Mängelansprüche verjähren 6 Monate nach Übergabe der Kaufsache. "
        "Weitergehende Gewährleistungsansprüche sind ausgeschlossen."
    )
    CLAUSE_VOID_12M_NEW = (
        "Die Gewährleistungsfrist beträgt 12 Monate für Neuwaren."
    )
    CLAUSE_VALID_24M = (
        "Für Mängel an der Kaufsache gilt eine Gewährleistungsfrist von 24 Monaten."
    )
    CLAUSE_VALID_12M_USED = (
        "Bei gebrauchten Waren beträgt die Verjährungsfrist für Mängelansprüche 12 Monate."
    )

    def test_void_6_month_warranty_b2c_new_goods(self):
        """Core test: 6 months < 24 months → VOID."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            goods_condition=GoodsCondition.NEW,
            limitation_period_months=6.0,
        )
        results = check_309_nr_8a(data, self.CLAUSE_VOID_6M)
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) >= 1

        ff_violation = next(r for r in void_results if r.sub_provision_id == "309_nr_8a_ff")
        assert ff_violation.severity == "HIGH"
        assert ff_violation.threshold_applied["minimum_months"] == 24.0
        assert ff_violation.extracted_value["limitation_period_months"] == 6.0
        assert "§ 438" in ff_violation.substitution_rule or "§ 438" in (ff_violation.substitution_effect_de or "")

    def test_void_12_month_warranty_b2c_new_goods(self):
        """12 months for new goods in B2C < 24 months → VOID."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            goods_condition=GoodsCondition.NEW,
            limitation_period_months=12.0,
        )
        results = check_309_nr_8a(data, self.CLAUSE_VOID_12M_NEW)
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) >= 1
        ff_violation = next(r for r in void_results if r.sub_provision_id == "309_nr_8a_ff")
        assert ff_violation.threshold_applied["minimum_months"] == 24.0

    def test_valid_24_month_warranty_b2c_new_goods(self):
        """24 months = statutory minimum for B2C new goods → VALID."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            goods_condition=GoodsCondition.NEW,
            limitation_period_months=24.0,
        )
        results = check_309_nr_8a(data, self.CLAUSE_VALID_24M)
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) == 0

    def test_valid_12_month_warranty_b2c_used_goods(self):
        """12 months for used goods in B2C = statutory minimum → VALID."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            goods_condition=GoodsCondition.USED,
            limitation_period_months=12.0,
        )
        results = check_309_nr_8a(data, self.CLAUSE_VALID_12M_USED)
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) == 0

    def test_void_6_month_warranty_b2c_used_goods(self):
        """6 months for used goods < 12 months minimum → VOID."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            goods_condition=GoodsCondition.USED,
            limitation_period_months=6.0,
        )
        results = check_309_nr_8a(data, "Gebrauchte Waren: Gewährleistungsfrist 6 Monate.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) >= 1
        ff = next(r for r in void_results if r.sub_provision_id == "309_nr_8a_ff")
        assert ff.threshold_applied["minimum_months"] == 12.0

    def test_void_excludes_defect_claims(self):
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            excludes_defect_claims=True,
        )
        results = check_309_nr_8a(data, "Gewährleistung ist ausgeschlossen.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert any(r.sub_provision_id == "309_nr_8a_aa" for r in void_results)

    def test_void_manufacturer_warranty_only(self):
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            limits_to_third_party_warranty=True,
        )
        results = check_309_nr_8a(data, "Es gilt nur die Herstellergarantie.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert any(r.sub_provision_id == "309_nr_8a_bb" for r in void_results)

    def test_valid_b2b_12_month_warranty(self):
        """B2B: 12 months is permissible minimum."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=False,
            goods_condition=GoodsCondition.NEW,
            limitation_period_months=12.0,
        )
        results = check_309_nr_8a(data, "Gewährleistungsfrist: 12 Monate (B2B).")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) == 0

    # ─── Sub-provision gap tests: 8a_cc and 8a_dd ────────────────────────

    def test_void_nacherfuellung_conditioned_on_payment(self):
        """§ 309 Nr. 8a lit. dd: Making Nacherfüllung contingent on payment."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            nacherfuellung_conditioned_on_payment=True,
        )
        results = check_309_nr_8a(data, "Nacherfüllung wird nur gegen vollständige Zahlung des Kaufpreises durchgeführt.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert any(r.sub_provision_id == "309_nr_8a_dd" for r in void_results)

    def test_valid_nacherfuellung_not_conditioned(self):
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            nacherfuellung_conditioned_on_payment=False,
        )
        results = check_309_nr_8a(data, "Nacherfüllung erfolgt kostenfrei.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) == 0

    def test_void_multiple_8a_violations(self):
        """Clause violating both 8a_aa and 8a_ff simultaneously."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            excludes_defect_claims=True,
            limitation_period_months=6.0,
            nacherfuellung_conditioned_on_payment=True,
        )
        results = check_309_nr_8a(data, "Gewährleistung ausgeschlossen, hilfsweise 6 Monate, Nacherfüllung nur gegen Zahlung.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        sub_ids = {r.sub_provision_id for r in void_results}
        assert "309_nr_8a_aa" in sub_ids
        assert "309_nr_8a_ff" in sub_ids
        assert "309_nr_8a_dd" in sub_ids


# ─── § 309 Nr. 8b — Mängelrechte bei Werkverträgen ──────────────────────────

class TestNr8bWorksContract:
    def test_void_only_nacherfuellung(self):
        data = WarrantyClauseData(
            contract_type=ContractType.WERKVERTRAG,
            minderung_excluded=True,
            ruecktritt_excluded=True,
        )
        results = check_309_nr_8b(data, "Mängelrechte beschränken sich auf Nacherfüllung.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert any(r.sub_provision_id == "309_nr_8b_bb" for r in void_results)

    def test_void_short_limitation_period(self):
        data = WarrantyClauseData(
            contract_type=ContractType.WERKVERTRAG,
            limitation_period_months=6.0,
        )
        results = check_309_nr_8b(data, "Mängelansprüche: 6 Monate Verjährungsfrist.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert any(r.sub_provision_id == "309_nr_8b_ee" for r in void_results)

    def test_valid_works_contract_no_issues(self):
        data = WarrantyClauseData(contract_type=ContractType.WERKVERTRAG)
        results = check_309_nr_8b(data, "Es gelten die gesetzlichen Gewährleistungsvorschriften.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) == 0

    # ─── Sub-provision gap tests: 8b_aa, 8b_cc, 8b_dd ───────────────────

    def test_void_excludes_defect_claims_works(self):
        """§ 309 Nr. 8b lit. aa: Excluding defect claims in works contract."""
        data = WarrantyClauseData(
            contract_type=ContractType.WERKVERTRAG,
            excludes_defect_claims=True,
        )
        results = check_309_nr_8b(data, "Mängelansprüche des Bestellers sind insgesamt ausgeschlossen.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert any(r.sub_provision_id == "309_nr_8b_aa" for r in void_results)

    def test_void_nacherfuellung_costs_excluded(self):
        """§ 309 Nr. 8b lit. cc: Excluding costs of subsequent performance."""
        data = WarrantyClauseData(
            contract_type=ContractType.WERKVERTRAG,
            nacherfuellung_costs_excluded=True,
        )
        results = check_309_nr_8b(data, "Der Besteller trägt die Kosten der Nachbesserung (Arbeits- und Materialkosten) selbst.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert any(r.sub_provision_id == "309_nr_8b_cc" for r in void_results)

    def test_valid_nacherfuellung_costs_borne_by_contractor(self):
        data = WarrantyClauseData(
            contract_type=ContractType.WERKVERTRAG,
            nacherfuellung_costs_excluded=False,
        )
        results = check_309_nr_8b(data, "Die Kosten der Nacherfüllung trägt der Auftragnehmer.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) == 0

    def test_void_multiple_8b_violations(self):
        """Clause violating 8b_aa + 8b_bb + 8b_cc simultaneously."""
        data = WarrantyClauseData(
            contract_type=ContractType.WERKVERTRAG,
            excludes_defect_claims=True,
            minderung_excluded=True,
            ruecktritt_excluded=True,
            nacherfuellung_costs_excluded=True,
            limitation_period_months=3.0,
        )
        results = check_309_nr_8b(data, "Mängel ausgeschlossen, nur Nacherfüllung auf Kosten des Bestellers, 3 Monate.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        sub_ids = {r.sub_provision_id for r in void_results}
        assert "309_nr_8b_aa" in sub_ids
        assert "309_nr_8b_bb" in sub_ids
        assert "309_nr_8b_cc" in sub_ids
        assert "309_nr_8b_ee" in sub_ids


# ─── § 309 Nr. 9 — Laufzeit bei Dauerschuldverhältnissen ────────────────────

class TestNr9Duration:
    def test_void_initial_term_3_years(self):
        data = DurationClauseData(initial_term_months=36.0)
        results = check_309_nr_9(data, "Vertragslaufzeit: 3 Jahre.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert any(r.sub_provision_id == "309_nr_9a" for r in void_results)

    def test_void_tacit_extension_2_years(self):
        data = DurationClauseData(tacit_extension_months=24.0)
        results = check_309_nr_9(data, "Stillschweigende Verlängerung um 24 Monate.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert any(r.sub_provision_id == "309_nr_9b" for r in void_results)

    def test_void_notice_period_6_months(self):
        data = DurationClauseData(notice_period_months=6.0)
        results = check_309_nr_9(data, "Kündigungsfrist: 6 Monate vor Vertragsende.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert any(r.sub_provision_id == "309_nr_9c" for r in void_results)

    def test_valid_all_within_limits(self):
        data = DurationClauseData(
            initial_term_months=24.0,
            tacit_extension_months=12.0,
            notice_period_months=3.0,
        )
        results = check_309_nr_9(data, "Laufzeit 2 Jahre, Verlängerung 1 Jahr, Kündigungsfrist 3 Monate.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) == 0

    def test_void_multiple_violations(self):
        data = DurationClauseData(
            initial_term_months=36.0,
            tacit_extension_months=24.0,
            notice_period_months=6.0,
        )
        results = check_309_nr_9(data, "Laufzeit 3 Jahre, Verlängerung 2 Jahre, Kündigung 6 Monate.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) == 3

    def test_boundary_exactly_24_months(self):
        data = DurationClauseData(initial_term_months=24.0)
        results = check_309_nr_9(data, "Laufzeit: genau 24 Monate.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) == 0

    def test_void_just_over_24_months(self):
        data = DurationClauseData(initial_term_months=25.0)
        results = check_309_nr_9(data, "Laufzeit: 25 Monate.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) == 1


# ─── § 309 Nr. 10 — Wechsel des Vertragspartners ────────────────────────────

class TestNr10PartySubstitution:
    def test_void_substitution_without_withdrawal_right(self):
        data = PartySubstitutionClauseData(allows_substitution=True, grants_withdrawal_right=False)
        result = check_309_nr_10(data, "Der Anbieter kann Rechte und Pflichten auf Dritte übertragen.")
        assert result.status == ComplianceStatus.VOID

    def test_valid_substitution_with_withdrawal_right(self):
        data = PartySubstitutionClauseData(allows_substitution=True, grants_withdrawal_right=True)
        result = check_309_nr_10(data, "Übertragung mit Rücktrittsrecht des Kunden.")
        assert result.status == ComplianceStatus.VALID

    def test_valid_no_substitution(self):
        data = PartySubstitutionClauseData(allows_substitution=False)
        result = check_309_nr_10(data, "Die Leistung wird vom Anbieter persönlich erbracht.")
        assert result.status == ComplianceStatus.VALID


# ─── § 309 Nr. 11 — Haftung des Abschlussvertreters ─────────────────────────

class TestNr11AgentLiability:
    def test_void_agent_personal_liability(self):
        data = AgentLiabilityClauseData(imposes_agent_liability=True, exceeds_statutory_liability=True)
        result = check_309_nr_11(data, "Der Vertreter des Kunden haftet persönlich für alle Verbindlichkeiten.")
        assert result.status == ComplianceStatus.VOID

    def test_valid_no_agent_clause(self):
        data = AgentLiabilityClauseData(imposes_agent_liability=False)
        result = check_309_nr_11(data, "Zahlung innerhalb von 30 Tagen.")
        assert result.status == ComplianceStatus.VALID


# ─── § 309 Nr. 12 — Beweislast ───────────────────────────────────────────────

class TestNr12ProofBurden:
    def test_void_proof_shift_users_sphere(self):
        data = ProofBurdenClauseData(
            shifts_burden_to_counterparty=True,
            for_matters_in_users_sphere=True,
        )
        result = check_309_nr_12(data, "Der Kunde muss nachweisen, dass die Lieferung fehlerhaft war.")
        assert result.status == ComplianceStatus.VOID
        assert result.sub_provision_id == "309_nr_12a"

    def test_void_confirmation_fiction(self):
        data = ProofBurdenClauseData(has_confirmation_fiction=True)
        result = check_309_nr_12(data, "Schweigt der Kunde auf die Rechnung, gilt diese als anerkannt.")
        assert result.status == ComplianceStatus.VOID
        assert result.sub_provision_id == "309_nr_12b"

    def test_needs_review_unclear_sphere(self):
        data = ProofBurdenClauseData(
            shifts_burden_to_counterparty=True,
            for_matters_in_users_sphere=False,
        )
        result = check_309_nr_12(data, "Der Kunde trägt die Beweislast.")
        assert result.status == ComplianceStatus.NEEDS_REVIEW

    def test_valid_no_shift(self):
        data = ProofBurdenClauseData(shifts_burden_to_counterparty=False)
        result = check_309_nr_12(data, "Es gelten die gesetzlichen Beweislastregeln.")
        assert result.status == ComplianceStatus.VALID


# ─── § 309 Nr. 13 — Form von Anzeigen und Erklärungen ───────────────────────

class TestNr13NoticeForm:
    def test_void_notarial_form_required(self):
        data = NoticeFormClauseData(requires_form=True, requires_notarial_form=True)
        result = check_309_nr_13(data, "Kündigungen bedürfen der notariellen Beurkundung.")
        assert result.status == ComplianceStatus.VOID
        assert "notarielle Form" in result.reason_de

    def test_void_registered_mail_required(self):
        data = NoticeFormClauseData(requires_form=True, requires_registered_mail=True)
        result = check_309_nr_13(data, "Mängelanzeigen sind per Einschreiben mit Rückschein zu übermitteln.")
        assert result.status == ComplianceStatus.VOID

    def test_valid_schriftform(self):
        data = NoticeFormClauseData(requires_form=True, requires_stricter_than_schriftform=False)
        result = check_309_nr_13(data, "Kündigungen bedürfen der Schriftform.")
        assert result.status == ComplianceStatus.VALID

    def test_valid_no_form_requirement(self):
        data = NoticeFormClauseData(requires_form=False)
        result = check_309_nr_13(data, "Standardbedingungen für die Leistungserbringung.")
        assert result.status == ComplianceStatus.VALID


# ─── § 309 Nr. 14 — Kein Zugang unter Fiktion ───────────────────────────────

class TestNr14DeemedReceipt:
    def test_void_deemed_receipt_user_declaration(self):
        data = DeemedReceiptClauseData(deems_receipt_of_user_declaration=True)
        result = check_309_nr_14(data, "Unsere AGB-Änderungen gelten als zugegangen mit Versand.")
        results = [result] if not isinstance(result, list) else result
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) >= 1

    def test_void_silence_as_declaration(self):
        data = DeemedReceiptClauseData(deems_counterparty_declaration=True)
        results = check_309_nr_14(data, "Schweigt der Kunde 7 Tage, gilt dies als Zustimmung.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) >= 1

    def test_valid_no_fiction(self):
        data = DeemedReceiptClauseData(
            deems_receipt_of_user_declaration=False,
            deems_counterparty_declaration=False,
        )
        results = check_309_nr_14(data, "Der Zugang von Erklärungen richtet sich nach § 130 BGB.")
        valid_results = [r for r in results if r.status == ComplianceStatus.VALID]
        assert len(valid_results) >= 1


# ─── § 309 Nr. 15 — Abtretungsausschluss ────────────────────────────────────

class TestNr15Assignment:
    def test_void_assignment_excluded(self):
        data = AssignmentClauseData(
            excludes_assignment=True,
            applies_to_monetary_claims=True,
        )
        result = check_309_nr_15(data, "Die Abtretung von Ansprüchen des Kunden gegen uns ist ausgeschlossen.")
        assert result.status == ComplianceStatus.VOID

    def test_valid_no_exclusion(self):
        data = AssignmentClauseData(excludes_assignment=False, restricts_assignment=False)
        result = check_309_nr_15(data, "Standardlieferbedingungen.")
        assert result.status == ComplianceStatus.VALID

    def test_needs_review_unclear_scope(self):
        data = AssignmentClauseData(
            restricts_assignment=True,
            applies_to_monetary_claims=False,
        )
        result = check_309_nr_15(data, "Übertragung von Rechten nur mit Zustimmung.")
        assert result.status == ComplianceStatus.NEEDS_REVIEW


# ─── § 309 Nr. 16 — Einschränkung der Zurückbehaltung ───────────────────────

class TestNr16Retention:
    def test_void_retention_right_excluded(self):
        data = RetentionClauseData(excludes_retention_right=True)
        results = check_309_nr_16(data, "Ein Zurückbehaltungsrecht des Kunden ist ausgeschlossen.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert any(r.sub_provision_id == "309_nr_16a" for r in void_results)

    def test_void_advance_performance_without_security(self):
        data = RetentionClauseData(
            imposes_advance_performance=True,
            advance_performance_without_security=True,
        )
        results = check_309_nr_16(data, "Der Kunde leistet Vorkasse ohne Sicherheitsleistung des Anbieters.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert any(r.sub_provision_id == "309_nr_16b" for r in void_results)

    def test_valid_no_restriction(self):
        data = RetentionClauseData(
            excludes_retention_right=False,
            restricts_retention_right=False,
        )
        results = check_309_nr_16(data, "Zahlungsbedingungen gemäß gesetzlicher Regelung.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) == 0


# ─── Integration: Checker module ─────────────────────────────────────────────

class TestChecker:
    def test_check_clause_with_data_warranty(self):
        from silent_law.validation.checker import check_clause_with_data

        result = check_clause_with_data(
            clause_text="Mängelansprüche verjähren in 6 Monaten.",
            extracted_data={
                "309_nr_8a": WarrantyClauseData(
                    contract_type=ContractType.KAUFVERTRAG,
                    is_b2c=True,
                    limitation_period_months=6.0,
                )
            },
        )
        assert result.is_void
        assert len(result.violations) >= 1
        assert result.overall_status.value == "VOID"

    def test_check_clause_multiple_prohibitions(self):
        from silent_law.validation.checker import check_clause_with_data

        result = check_clause_with_data(
            clause_text="Haftung ausgeschlossen; Aufrechnung ausgeschlossen.",
            extracted_data={
                "309_nr_7": LiabilityClauseData(
                    excludes_liability=True,
                    excludes_personal_injury=True,
                    excludes_gross_negligence=True,
                ),
                "309_nr_3": SetOffClauseData(
                    excludes_set_off=True,
                    only_excludes_disputed=False,
                ),
            },
        )
        assert result.is_void
        paragraphs = [v.paragraph for v in result.violations]
        assert "§ 309 Nr. 7 BGB" in paragraphs
        assert "§ 309 Nr. 3 BGB" in paragraphs

    def test_aggregate_results(self):
        from silent_law.validation.checker import check_clause_with_data, aggregate_results
        from silent_law.validation.models import ClauseType

        results = []
        # Void clause
        r1 = check_clause_with_data(
            "6 Monate Gewährleistung.",
            {"309_nr_8a": WarrantyClauseData(contract_type=ContractType.KAUFVERTRAG, is_b2c=True, limitation_period_months=6)},
            ClauseType.WARRANTY,
            clause_index=1,
        )
        # Valid clause
        r2 = check_clause_with_data(
            "Preise sind fest vereinbart.",
            {"309_nr_1": PriceClauseData(has_price_increase=False)},
            ClauseType.PRICE,
            clause_index=2,
        )
        results = [r1, r2]
        contract = aggregate_results(results)
        assert contract.void_clauses == 1
        assert contract.valid_clauses == 1
        assert contract.total_clauses_checked == 2
        assert contract.has_violations


# ─── Knowledge base loader tests ─────────────────────────────────────────────

class TestKnowledgeBase:
    def test_all_prohibitions_loaded(self):
        """§ 309 BGB has 16 numbered prohibitions; Nr. 8 splits into 8a and 8b → 17 entries."""
        from silent_law.knowledge.loader import get_all_prohibitions
        prohibitions = get_all_prohibitions()
        # 1–7 (7 entries) + 8a + 8b (2 entries) + 9–16 (8 entries) = 17 entries
        assert len(prohibitions) == 17
        ids = [p["id"] for p in prohibitions]
        assert "309_nr_8a" in ids
        assert "309_nr_8b" in ids

    def test_prohibition_by_number(self):
        from silent_law.knowledge.loader import get_prohibition_by_number
        p = get_prohibition_by_number("8a")
        assert p is not None
        assert p["paragraph"] == "§ 309 Nr. 8a BGB"

    def test_substitution_loaded(self):
        from silent_law.knowledge.loader import get_substitution
        s = get_substitution("309_nr_8a")
        assert s is not None
        assert "substitution_rule" in s

    def test_all_substitutions_have_practical_effect(self):
        from silent_law.knowledge.loader import load_substitutions
        data = load_substitutions()
        for sub in data["substitutions"]:
            rule = sub.get("substitution_rule", {})
            assert rule.get("practical_effect_en"), f"Missing practical_effect_en for {sub['prohibition_id']}"
            assert rule.get("statute"), f"Missing statute for {sub['prohibition_id']}"

    def test_all_prohibitions_have_substitutions(self):
        from silent_law.knowledge.loader import get_all_prohibitions, get_substitution
        for p in get_all_prohibitions():
            sub = get_substitution(p["id"])
            assert sub is not None, f"Missing substitution for {p['id']}"


# ─── Task 1: B2B Regime Toggle ──────────────────────────────────────────────

class TestB2BRegimeToggle:
    """
    B2B Regime Toggle Test — The "Vicarious Agent" Liability Shield.

    Same clause run twice: once B2C_AGB (→ VOID), once B2B (→ INDICATIVE_VIOLATION).
    Verifies that the same symbolic match produces different output statuses
    based solely on the regime field.
    """

    CLAUSE_VICARIOUS_AGENT = (
        "Die Haftung des Lieferanten für mittelbare Schäden, entgangenen Gewinn und "
        "Produktionsausfälle wird vollumfänglich ausgeschlossen, gleich aus welchem "
        "Rechtsgrund. Ferner ist die Haftung für grobes Verschulden (Vorsatz und grobe "
        "Fahrlässigkeit) von einfachen Erfüllungsgehilfen, die nicht zu den gesetzlichen "
        "Vertretern oder leitenden Angestellten des Lieferanten gehören, auf den "
        "vertragstypisch vorhersehbaren Schaden begrenzt, maximal jedoch auf 5 % des "
        "jeweiligen Netto-Auftragswerts."
    )

    # Extracted data: clause limits/excludes gross negligence liability
    EXTRACTED_DATA = {
        "309_nr_7": {
            "excludes_liability": True,
            "limits_liability": True,
            "excludes_personal_injury": False,
            "excludes_gross_negligence": True,
            "excludes_intent": False,
        }
    }

    def test_b2c_returns_void(self):
        """B2C: § 309 Nr. 7b violation → VOID with substitution rule."""
        result = check_clause_with_data(
            clause_text=self.CLAUSE_VICARIOUS_AGENT,
            extracted_data=self.EXTRACTED_DATA,
            regime=Regime.B2C_AGB,
        )
        assert result.is_void
        assert result.overall_status == ComplianceStatus.VOID
        assert len(result.violations) >= 1
        assert len(result.indicative_violations) == 0

        # Check substitution is present
        v = result.violations[0]
        assert v.paragraph == "§ 309 Nr. 7 BGB"
        assert v.sub_provision_id == "309_nr_7b"
        assert v.substitution_rule is not None

    def test_b2b_returns_indicative_violation(self):
        """B2B: Same symbolic match → INDICATIVE_VIOLATION, no substitution."""
        result = check_clause_with_data(
            clause_text=self.CLAUSE_VICARIOUS_AGENT,
            extracted_data=self.EXTRACTED_DATA,
            regime=Regime.B2B,
        )
        assert not result.is_void
        assert result.has_indicative_violations
        assert result.overall_status == ComplianceStatus.INDICATIVE_VIOLATION
        assert len(result.violations) == 0
        assert len(result.indicative_violations) >= 1

        # Check INDICATIVE_VIOLATION properties
        iv = result.indicative_violations[0]
        assert iv.status == ComplianceStatus.INDICATIVE_VIOLATION
        assert iv.paragraph == "§ 309 Nr. 7 BGB"
        assert iv.sub_provision_id == "309_nr_7b"
        # B2B: no substitution rules
        assert iv.substitution_rule is None
        assert iv.substitution_effect_de is None
        assert iv.substitution_effect_en is None
        # B2B: § 307 note present
        assert "§ 307" in iv.needs_review_reason
        assert "Indizwirkung" in iv.needs_review_reason
        assert "§ 310 Abs. 1 BGB" in iv.needs_review_reason

    def test_individual_skips_validation(self):
        """INDIVIDUAL: § 309 doesn't apply → skip, return NEEDS_REVIEW note."""
        result = check_clause_with_data(
            clause_text=self.CLAUSE_VICARIOUS_AGENT,
            extracted_data=self.EXTRACTED_DATA,
            regime=Regime.INDIVIDUAL,
        )
        assert not result.is_void
        assert not result.has_indicative_violations
        assert result.overall_status == ComplianceStatus.NEEDS_REVIEW
        assert len(result.violations) == 0
        assert len(result.indicative_violations) == 0
        assert len(result.needs_review) == 1
        assert "§ 305 Abs. 1 BGB" in result.needs_review[0].needs_review_reason

    def test_b2b_warranty_indicative_violation(self):
        """B2B + warranty period below threshold → INDICATIVE_VIOLATION."""
        result = check_clause_with_data(
            clause_text="Mängelansprüche verjähren in 6 Monaten.",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6.0,
                }
            },
            regime=Regime.B2B,
        )
        assert result.overall_status == ComplianceStatus.INDICATIVE_VIOLATION
        assert len(result.indicative_violations) >= 1
        iv = next(iv for iv in result.indicative_violations
                  if iv.sub_provision_id == "309_nr_8a_ff")
        assert iv.substitution_rule is None
        assert "§ 307" in iv.needs_review_reason

    def test_b2b_aggregate_results(self):
        """B2B aggregate: indicative violations counted separately."""
        r1 = check_clause_with_data(
            "Haftung für grobe Fahrlässigkeit ausgeschlossen.",
            {"309_nr_7": {"excludes_liability": True, "excludes_gross_negligence": True,
                          "excludes_personal_injury": False}},
            regime=Regime.B2B,
        )
        r2 = check_clause_with_data(
            "Preise sind fest.",
            {"309_nr_1": {"has_price_increase": False, "increase_window_months": 12}},
            regime=Regime.B2B,
        )
        contract = aggregate_results([r1, r2], regime=Regime.B2B)
        assert contract.void_clauses == 0
        assert contract.indicative_violation_clauses == 1
        assert contract.valid_clauses == 1
        assert contract.regime == Regime.B2B

    def test_regime_default_is_b2c(self):
        """Default regime is B2C_AGB if not specified."""
        result = check_clause_with_data(
            clause_text="Haftung ausgeschlossen.",
            extracted_data={
                "309_nr_7": {"excludes_liability": True, "excludes_gross_negligence": True,
                             "excludes_personal_injury": False}
            },
        )
        assert result.regime == Regime.B2C_AGB
        assert result.overall_status == ComplianceStatus.VOID


# ─── Task 2: Multi-Violation Clause Extraction ──────────────────────────────

class TestMultiViolationClause:
    """
    Multi-Violation Clause Test — The "Comprehensive Warranty Package" (Clause 6.4).

    A single paragraph containing two distinct legal elements:
    1. Warranty period 6 months → VOID (§ 309 Nr. 8a)
    2. Consequential damages cap at purchase price → NEEDS_REVIEW (§ 307)

    Tests that the system can return VOID on one element and NEEDS_REVIEW on
    another from a single clause.
    """

    CLAUSE_WARRANTY_PACKAGE = (
        "Im Rahmen unseres Kundenservice-Versprechens gewähren wir Ihnen ein "
        "umfassendes Garantiepaket: Sämtliche Mängelansprüche des Kunden – gleich "
        "welcher Art – verjähren innerhalb von sechs (6) Monaten ab Übergabe der "
        "Ware, soweit gesetzlich zulässig. Darüber hinaus ist die Haftung des "
        "Verkäufers für mittelbare Schäden und Folgeschäden, die aus der Nutzung "
        "des Geräts entstehen, auf einen Betrag begrenzt, der dem einfachen "
        "Kaufpreis des Geräts entspricht, sofern diese Schäden nicht auf einer "
        "vorsätzlichen oder grob fahrlässigen Pflichtverletzung des Verkäufers "
        "beruhen. Dieses Schutzpaket ergänzt Ihre gesetzlichen Rechte und stellt "
        "sicher, dass Sie stets fair behandelt werden."
    )

    def test_multi_violation_void_and_needs_review(self):
        """Core test: single clause → 1 VOID + 1 NEEDS_REVIEW."""
        result = check_clause_with_data(
            clause_text=self.CLAUSE_WARRANTY_PACKAGE,
            extracted_data={
                # Element 1: Warranty period 6 months → § 309 Nr. 8a
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6.0,
                },
                # Element 2: Consequential damages cap → outside § 309 scope
                # Carve-outs for intent/gross negligence mean § 309 Nr. 7a/7b
                # are NOT triggered. Needs § 307 balancing test.
                "review_notes": [
                    {
                        "note": (
                            "Consequential damages capped at purchase price with "
                            "carve-outs for intent and gross negligence. This is NOT "
                            "a clear § 309 violation (§ 309 Nr. 7a/7b not triggered "
                            "due to carve-outs). Requires § 307 BGB balancing test: "
                            "is the cap proportionate? Does it deprive the buyer of "
                            "meaningful recourse?"
                        ),
                        "statutory_pointer": "§ 307 BGB",
                        "confidence": 0.7,
                    }
                ],
            },
            regime=Regime.B2C_AGB,
        )

        # Overall status should be VOID (worst of VOID + NEEDS_REVIEW)
        assert result.overall_status == ComplianceStatus.VOID

        # Element 1: VOID — warranty period
        assert len(result.violations) >= 1
        warranty_violation = next(
            v for v in result.violations if v.sub_provision_id == "309_nr_8a_ff"
        )
        assert warranty_violation.status == ComplianceStatus.VOID
        assert warranty_violation.paragraph == "§ 309 Nr. 8a BGB"
        assert warranty_violation.extracted_value["limitation_period_months"] == 6.0
        assert warranty_violation.threshold_applied["minimum_months"] == 24.0
        assert warranty_violation.substitution_rule is not None

        # Element 2: NEEDS_REVIEW — consequential damages
        assert len(result.needs_review) >= 1
        review = next(
            r for r in result.needs_review if "§ 307 BGB" == r.paragraph
        )
        assert review.status == ComplianceStatus.NEEDS_REVIEW
        assert "Consequential damages" in review.needs_review_reason
        assert review.confidence == 0.7

    def test_multi_violation_with_liability_check(self):
        """
        Multi-violation: warranty + liability check where the liability element
        passes through the validator (not just review_notes).
        """
        result = check_clause_with_data(
            clause_text=self.CLAUSE_WARRANTY_PACKAGE,
            extracted_data={
                # Element 1: Warranty period → VOID
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6.0,
                },
                # Element 2: Liability check — carve-outs mean NO violation
                "309_nr_7": {
                    "excludes_liability": False,
                    "limits_liability": True,
                    "excludes_personal_injury": False,
                    "excludes_gross_negligence": False,
                    "excludes_intent": False,
                },
            },
            regime=Regime.B2C_AGB,
        )

        # Warranty: VOID
        assert len(result.violations) >= 1
        assert any(v.sub_provision_id == "309_nr_8a_ff" for v in result.violations)

        # Liability: limits_liability=True but no specific triggers →
        # validator returns NEEDS_REVIEW (broad clause without specifics)
        assert len(result.needs_review) >= 1
        assert any(
            r.paragraph == "§ 309 Nr. 7 BGB"
            for r in result.needs_review
        )

    def test_multi_violation_b2b_regime(self):
        """Multi-violation in B2B: warranty violation → INDICATIVE_VIOLATION."""
        result = check_clause_with_data(
            clause_text=self.CLAUSE_WARRANTY_PACKAGE,
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6.0,
                },
                "review_notes": [
                    {
                        "note": "Consequential damages cap requires § 307 review.",
                        "statutory_pointer": "§ 307 BGB",
                        "confidence": 0.7,
                    }
                ],
            },
            regime=Regime.B2B,
        )

        # B2B: warranty violation → INDICATIVE_VIOLATION (not VOID)
        assert result.overall_status == ComplianceStatus.INDICATIVE_VIOLATION
        assert len(result.violations) == 0
        assert len(result.indicative_violations) >= 1
        iv = result.indicative_violations[0]
        assert "§ 307" in iv.needs_review_reason

        # Review notes still present
        assert len(result.needs_review) >= 1

    def test_review_notes_only(self):
        """Clause with only review_notes → NEEDS_REVIEW."""
        result = check_clause_with_data(
            clause_text="Some clause about data processing terms.",
            extracted_data={
                "review_notes": [
                    {
                        "note": "Data processing terms outside § 309 scope.",
                        "statutory_pointer": "§ 307 BGB",
                        "confidence": 0.5,
                    }
                ],
            },
        )
        assert result.overall_status == ComplianceStatus.NEEDS_REVIEW
        assert len(result.needs_review) == 1
        assert len(result.violations) == 0

    def test_review_notes_empty_list_no_effect(self):
        """Empty review_notes list should not produce any results."""
        result = check_clause_with_data(
            clause_text="Standard terms.",
            extracted_data={
                "309_nr_1": {"has_price_increase": False, "increase_window_months": 12},
                "review_notes": [],
            },
        )
        assert result.overall_status == ComplianceStatus.VALID

    def test_soweit_gesetzlich_zulaessig_does_not_save(self):
        """
        The phrase 'soweit gesetzlich zulässig' does NOT save a clause.
        Validator should still return VOID for 6-month warranty.
        """
        clause_with_salvatory = (
            "Sämtliche Mängelansprüche verjähren innerhalb von sechs (6) Monaten, "
            "soweit gesetzlich zulässig."
        )
        result = check_clause_with_data(
            clause_text=clause_with_salvatory,
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6.0,
                },
            },
        )
        assert result.overall_status == ComplianceStatus.VOID
        assert len(result.violations) >= 1


# ─── Task 3: Pre-Routing Classifier ─────────────────────────────────────────

class TestPreRoutingClassifier:
    """
    Pre-Routing Scope Test — The "Complex Installation" Clause (Test Case 3).

    Verifies that out-of-scope clauses are routed to NEEDS_REVIEW with the
    correct statutory pointer, instead of being shoehorned into the nearest
    § 309 prohibition.
    """

    CLAUSE_COMPLEX_INSTALLATION = (
        "Complex installations automatically trigger a secondary service contract "
        "at a flat fee of €125.00, payable immediately on-site, regardless of "
        "whether the technician successfully resolves the third-party structural defect."
    )

    CLAUSE_COMPLEX_INSTALLATION_DE = (
        "Komplexe Installationen lösen automatisch einen sekundären Servicevertrag "
        "zu einer Pauschale von 125,00 € aus, zahlbar sofort vor Ort, unabhängig "
        "davon, ob der Techniker den Drittanbieter-Strukturmangel erfolgreich behebt."
    )

    def test_out_of_scope_305c_skips_309_validation(self):
        """OUT_OF_SCOPE_305c → NEEDS_REVIEW with § 305c pointer, no § 309 check."""
        result = check_clause_with_data(
            clause_text=self.CLAUSE_COMPLEX_INSTALLATION,
            extracted_data={
                "scope_classification": {
                    "scope": "OUT_OF_SCOPE_305c",
                    "confidence": 0.85,
                    "reasoning": (
                        "Clause triggers automatic secondary contract with no clear "
                        "connection to the main contract. This is a surprising clause "
                        "that the counterparty would not expect."
                    ),
                    "statutory_pointers": ["§ 305c BGB", "§ 307 BGB"],
                    "closest_309_prohibition": None,
                },
                # These § 309 extractions should be IGNORED because scope is out
                "309_nr_8b": {
                    "contract_type": "Werkvertrag",
                    "nacherfuellung_costs_excluded": True,
                },
            },
        )

        assert result.overall_status == ComplianceStatus.NEEDS_REVIEW
        # Must NOT have any VOID results — § 309 validators were skipped
        assert len(result.violations) == 0
        assert len(result.indicative_violations) == 0
        # Must have NEEDS_REVIEW with § 305c pointer
        assert len(result.needs_review) >= 1
        review = result.needs_review[0]
        assert review.paragraph == "§ 305c BGB"
        assert "305c" in review.needs_review_reason
        assert "surprising" in review.reason_en.lower()
        assert review.confidence == 0.85

    def test_out_of_scope_307_skips_309_validation(self):
        """OUT_OF_SCOPE_307 → NEEDS_REVIEW with § 307 pointer."""
        result = check_clause_with_data(
            clause_text="Der Anbieter entscheidet nach billigem Ermessen, ob eine Leistungsstörung vorliegt.",
            extracted_data={
                "scope_classification": {
                    "scope": "OUT_OF_SCOPE_307",
                    "confidence": 0.9,
                    "reasoning": "One-sided reasonableness standard controlled by the user.",
                    "statutory_pointers": ["§ 307 Abs. 1 BGB", "§ 307 Abs. 2 Nr. 1 BGB"],
                },
            },
        )

        assert result.overall_status == ComplianceStatus.NEEDS_REVIEW
        assert len(result.violations) == 0
        review = result.needs_review[0]
        assert review.paragraph == "§ 307 BGB"
        assert "307" in review.needs_review_reason

    def test_out_of_scope_308_skips_309_validation(self):
        """OUT_OF_SCOPE_308 → NEEDS_REVIEW with § 308 pointer."""
        result = check_clause_with_data(
            clause_text="Der Anbieter behält sich vor, die Leistung nach eigenem Ermessen zu ändern.",
            extracted_data={
                "scope_classification": {
                    "scope": "OUT_OF_SCOPE_308",
                    "confidence": 0.8,
                    "reasoning": "Modification reservation falls under § 308 Nr. 4 grey list.",
                    "statutory_pointers": ["§ 308 Nr. 4 BGB"],
                },
            },
        )

        assert result.overall_status == ComplianceStatus.NEEDS_REVIEW
        assert len(result.violations) == 0
        review = result.needs_review[0]
        assert review.paragraph == "§ 308 BGB"
        assert "308" in review.needs_review_reason

    def test_ambiguous_still_runs_309_engine(self):
        """AMBIGUOUS → § 309 engine runs, but ambiguity note is appended."""
        result = check_clause_with_data(
            clause_text="Mängelansprüche verjähren in 6 Monaten.",
            extracted_data={
                "scope_classification": {
                    "scope": "AMBIGUOUS",
                    "confidence": 0.6,
                    "reasoning": "Clause touches warranty (§ 309 Nr. 8a) but may also involve § 307 transparency issues.",
                    "statutory_pointers": ["§ 307 Abs. 1 S. 2 BGB"],
                    "closest_309_prohibition": "§ 309 Nr. 8a BGB",
                },
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6.0,
                },
            },
        )

        # AMBIGUOUS: § 309 engine still runs → VOID result expected
        assert result.overall_status == ComplianceStatus.VOID
        assert len(result.violations) >= 1
        assert any(v.sub_provision_id == "309_nr_8a_ff" for v in result.violations)
        # AMBIGUOUS note also appended
        assert any(
            "AMBIGUOUS" in r.needs_review_reason
            for r in result.needs_review
        )

    def test_in_scope_309_proceeds_normally(self):
        """IN_SCOPE_309 → normal § 309 validation, no extra notes."""
        result = check_clause_with_data(
            clause_text="Mängelansprüche verjähren in 6 Monaten.",
            extracted_data={
                "scope_classification": {
                    "scope": "IN_SCOPE_309",
                    "confidence": 0.95,
                    "reasoning": "Clear warranty period clause.",
                    "statutory_pointers": [],
                },
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6.0,
                },
            },
        )

        assert result.overall_status == ComplianceStatus.VOID
        assert len(result.violations) >= 1
        # No AMBIGUOUS notes
        assert not any(
            "AMBIGUOUS" in (r.needs_review_reason or "")
            for r in result.needs_review
        )

    def test_no_scope_classification_proceeds_normally(self):
        """No scope_classification key → normal § 309 validation (backward compat)."""
        result = check_clause_with_data(
            clause_text="Mängelansprüche verjähren in 6 Monaten.",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6.0,
                },
            },
        )

        assert result.overall_status == ComplianceStatus.VOID
        assert len(result.violations) >= 1

    def test_out_of_scope_with_review_notes(self):
        """OUT_OF_SCOPE_305c with additional review_notes — both captured."""
        result = check_clause_with_data(
            clause_text=self.CLAUSE_COMPLEX_INSTALLATION,
            extracted_data={
                "scope_classification": {
                    "scope": "OUT_OF_SCOPE_305c",
                    "confidence": 0.85,
                    "reasoning": "Surprising automatic secondary contract.",
                    "statutory_pointers": ["§ 305c BGB"],
                },
                "review_notes": [
                    {
                        "note": "Also potentially unfair under § 307 BGB transparency requirement.",
                        "statutory_pointer": "§ 307 Abs. 1 S. 2 BGB",
                        "confidence": 0.7,
                    }
                ],
            },
        )

        assert result.overall_status == ComplianceStatus.NEEDS_REVIEW
        assert len(result.violations) == 0
        # Should have 2 review notes: scope + review_notes
        assert len(result.needs_review) == 2
        paragraphs = [r.paragraph for r in result.needs_review]
        assert "§ 305c BGB" in paragraphs
        assert "§ 307 Abs. 1 S. 2 BGB" in paragraphs


# ─── Task 4: Additional Test Clauses ────────────────────────────────────────

class TestAdditionalClauses:
    """
    Task 4 test clauses:
    1. Friendly-sounding violation — 12-month warranty disguised as "satisfaction guarantee"
    2. Clean clause — zero violations, fully compliant AGB
    3. Multi-prohibition clause — short warranty + contractual penalty in one paragraph
    """

    # ─── 4a: The Friendly-Sounding Violation ────────────────────────────────

    CLAUSE_FRIENDLY_VIOLATION = (
        "Im Rahmen unserer Kundenzufriedenheitsgarantie sichern wir Ihnen eine "
        "umfangreiche Prüfung Ihres Produkts zu. Sollte sich innerhalb der ersten "
        "zwölf (12) Monate nach Lieferung ein Mangel zeigen, setzen wir alles daran, "
        "diesen schnell und unkompliziert für Sie zu beheben. Darüber hinausgehende "
        "Ansprüche sind nach Ablauf dieser Frist ausgeschlossen."
    )

    def test_friendly_violation_12_month_warranty_b2c_new(self):
        """
        12-month warranty for new B2C goods disguised as 'Kundenzufriedenheitsgarantie'.
        Tests that the extraction layer sees through generous framing.
        """
        result = check_clause_with_data(
            clause_text=self.CLAUSE_FRIENDLY_VIOLATION,
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 12.0,
                },
            },
        )

        assert result.overall_status == ComplianceStatus.VOID
        assert len(result.violations) >= 1
        ff = next(v for v in result.violations if v.sub_provision_id == "309_nr_8a_ff")
        assert ff.extracted_value["limitation_period_months"] == 12.0
        assert ff.threshold_applied["minimum_months"] == 24.0
        assert ff.substitution_rule is not None

    def test_friendly_violation_would_be_valid_for_used_goods(self):
        """Same 12-month period is VALID for used goods."""
        result = check_clause_with_data(
            clause_text=self.CLAUSE_FRIENDLY_VIOLATION,
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "used",
                    "limitation_period_months": 12.0,
                },
            },
        )

        # 12 months = statutory minimum for used goods → VALID
        void_results = [v for v in result.violations if v.sub_provision_id == "309_nr_8a_ff"]
        assert len(void_results) == 0

    # ─── 4b: The Clean Clause ─────────────────────────────────────────────

    CLAUSE_CLEAN = (
        "Die gesetzliche Gewährleistungsfrist beträgt 24 Monate ab Übergabe der "
        "Ware. Die Haftung des Verkäufers für Vorsatz und grobe Fahrlässigkeit "
        "bleibt unberührt. Die Aufrechnung mit unbestrittenen oder rechtskräftig "
        "festgestellten Gegenforderungen ist zulässig."
    )

    def test_clean_clause_no_violations(self):
        """Fully compliant AGB clause — zero violations."""
        result = check_clause_with_data(
            clause_text=self.CLAUSE_CLEAN,
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 24.0,
                },
                "309_nr_7": {
                    "excludes_liability": False,
                    "limits_liability": False,
                    "excludes_personal_injury": False,
                    "excludes_gross_negligence": False,
                    "excludes_intent": False,
                },
                "309_nr_3": {
                    "excludes_set_off": True,
                    "only_excludes_disputed": True,
                },
            },
        )

        assert result.overall_status == ComplianceStatus.VALID
        assert len(result.violations) == 0
        assert len(result.indicative_violations) == 0
        # Should have valid checks
        assert len(result.valid_checks) >= 1

    def test_clean_clause_no_false_positives(self):
        """System does NOT over-trigger on clean clause."""
        result = check_clause_with_data(
            clause_text=self.CLAUSE_CLEAN,
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 24.0,
                    "excludes_defect_claims": False,
                    "limits_to_third_party_warranty": False,
                    "nacherfuellung_conditioned_on_payment": False,
                    "minderung_excluded": False,
                    "ruecktritt_excluded": False,
                },
            },
        )

        # All checks should be valid
        for v in result.violations:
            assert False, f"False positive: {v.paragraph} {v.sub_provision_id}"

    # ─── 4c: The Multi-Prohibition Clause ─────────────────────────────────

    CLAUSE_MULTI_PROHIBITION = (
        "Mängelansprüche des Kunden verjähren innerhalb von sechs (6) Monaten "
        "ab Übergabe der Ware. Bei Nichtannahme der Ware wird eine Vertragsstrafe "
        "in Höhe von 20 % des Kaufpreises fällig."
    )

    def test_multi_prohibition_two_309_violations(self):
        """
        Single clause violating TWO DIFFERENT § 309 prohibitions:
        - § 309 Nr. 8a (6-month warranty)
        - § 309 Nr. 6 (contractual penalty for non-acceptance)
        """
        result = check_clause_with_data(
            clause_text=self.CLAUSE_MULTI_PROHIBITION,
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6.0,
                },
                "309_nr_6": {
                    "has_penalty": True,
                    "applies_to_non_acceptance": True,
                    "applies_to_late_payment": False,
                },
            },
        )

        assert result.overall_status == ComplianceStatus.VOID

        # Both violations present
        paragraphs = {v.paragraph for v in result.violations}
        assert "§ 309 Nr. 8a BGB" in paragraphs
        assert "§ 309 Nr. 6 BGB" in paragraphs

        # § 309 Nr. 8a: warranty period violation
        warranty_v = next(v for v in result.violations if v.paragraph == "§ 309 Nr. 8a BGB")
        assert warranty_v.sub_provision_id == "309_nr_8a_ff"
        assert warranty_v.extracted_value["limitation_period_months"] == 6.0
        assert warranty_v.substitution_rule is not None

        # § 309 Nr. 6: contractual penalty violation
        penalty_v = next(v for v in result.violations if v.paragraph == "§ 309 Nr. 6 BGB")
        assert penalty_v.substitution_rule is not None

    def test_multi_prohibition_b2b_both_indicative(self):
        """B2B: both violations → both INDICATIVE_VIOLATION."""
        result = check_clause_with_data(
            clause_text=self.CLAUSE_MULTI_PROHIBITION,
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6.0,
                },
                "309_nr_6": {
                    "has_penalty": True,
                    "applies_to_non_acceptance": True,
                    "applies_to_late_payment": False,
                },
            },
            regime=Regime.B2B,
        )

        assert result.overall_status == ComplianceStatus.INDICATIVE_VIOLATION
        assert len(result.violations) == 0
        assert len(result.indicative_violations) >= 2
        iv_paragraphs = {iv.paragraph for iv in result.indicative_violations}
        assert "§ 309 Nr. 8a BGB" in iv_paragraphs
        assert "§ 309 Nr. 6 BGB" in iv_paragraphs


# ─── P1 Critical Fixes — New Tests ──────────────────────────────────────────

from silent_law.validation.models import (
    CONFIDENCE_THRESHOLD, AGB_DISCLAIMER, REQUIRED_PARAMETERS,
)


class TestP1ConfidenceScoring:
    """Test that confidence is systematically populated across all statuses."""

    def test_void_result_has_confidence_1(self):
        """VOID results from deterministic checks should have confidence=1.0."""
        data = PriceClauseData(has_price_increase=True, increase_window_months=2)
        result = check_309_nr_1(data, "Test clause")
        assert result.status == ComplianceStatus.VOID
        assert result.confidence == 1.0

    def test_valid_result_has_confidence_1(self):
        """VALID results should have confidence=1.0."""
        data = PriceClauseData(has_price_increase=False)
        result = check_309_nr_1(data, "Test clause")
        assert result.status == ComplianceStatus.VALID
        assert result.confidence == 1.0

    def test_needs_review_has_lower_confidence(self):
        """NEEDS_REVIEW results should have confidence < 1.0."""
        data = PriceClauseData(has_price_increase=True, increase_window_months=None)
        result = check_309_nr_1(data, "Test clause")
        assert result.status == ComplianceStatus.NEEDS_REVIEW
        assert result.confidence < 1.0

    def test_confidence_threshold_constant_exists(self):
        """CONFIDENCE_THRESHOLD must be defined and in valid range."""
        assert CONFIDENCE_THRESHOLD == 0.75
        assert 0.0 < CONFIDENCE_THRESHOLD < 1.0

    def test_extraction_confidence_below_threshold_routes_to_review(self):
        """If extraction_confidence < CONFIDENCE_THRESHOLD, result should be NEEDS_REVIEW."""
        result = check_clause_with_data(
            clause_text="Test clause",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6,
                }
            },
            extraction_confidence=0.5,  # Below threshold
        )
        # Should have NEEDS_REVIEW due to low extraction confidence
        assert result.overall_status == ComplianceStatus.NEEDS_REVIEW
        assert len(result.needs_review) >= 1
        assert "confidence" in result.needs_review[0].needs_review_reason.lower()

    def test_extraction_confidence_above_threshold_proceeds(self):
        """If extraction_confidence >= CONFIDENCE_THRESHOLD, validation proceeds normally."""
        result = check_clause_with_data(
            clause_text="Test clause",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6,
                }
            },
            extraction_confidence=0.9,  # Above threshold
        )
        # Should detect the VOID warranty violation
        assert result.overall_status == ComplianceStatus.VOID

    def test_extraction_confidence_none_skips_check(self):
        """If extraction_confidence is None (not provided), threshold check is skipped."""
        result = check_clause_with_data(
            clause_text="Test clause",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6,
                }
            },
            # extraction_confidence not provided (defaults to None)
        )
        assert result.overall_status == ComplianceStatus.VOID


class TestP1ChecksPerformed:
    """Test that checks_performed is populated in results."""

    def test_checks_performed_populated_for_void(self):
        """VOID results should have checks_performed populated by checker."""
        result = check_clause_with_data(
            clause_text="Test warranty clause",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6,
                }
            },
        )
        assert len(result.violations) >= 1
        for v in result.violations:
            assert len(v.checks_performed) > 0, "VOID result must have checks_performed"

    def test_checks_performed_populated_for_valid(self):
        """VALID results should have checks_performed populated."""
        result = check_clause_with_data(
            clause_text="Test warranty clause",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 24,
                }
            },
        )
        assert len(result.valid_checks) >= 1
        for vc in result.valid_checks:
            assert len(vc.checks_performed) > 0, "VALID result must have checks_performed"

    def test_checks_performed_for_needs_review(self):
        """NEEDS_REVIEW from extraction confidence should list the check."""
        result = check_clause_with_data(
            clause_text="Test clause",
            extracted_data={
                "309_nr_1": {"has_price_increase": True}
            },
            extraction_confidence=0.3,
        )
        assert len(result.needs_review) >= 1
        assert "extraction_confidence_check" in result.needs_review[0].checks_performed


class TestP1Disclaimer:
    """Test that AGB disclaimer is present in results."""

    def test_disclaimer_constant_exists(self):
        """AGB_DISCLAIMER must be defined with expected content."""
        assert "§ 305 Abs. 1 BGB" in AGB_DISCLAIMER
        assert "individually negotiated" in AGB_DISCLAIMER.lower()
        assert "legal advice" in AGB_DISCLAIMER.lower()

    def test_disclaimer_in_clause_result(self):
        """ClauseCheckResult should contain the AGB disclaimer."""
        result = check_clause_with_data(
            clause_text="Test clause",
            extracted_data={"309_nr_1": {"has_price_increase": False}},
        )
        assert result.disclaimer == AGB_DISCLAIMER

    def test_disclaimer_in_contract_result(self):
        """ContractCheckResult should contain the AGB disclaimer."""
        clause_result = check_clause_with_data(
            clause_text="Test clause",
            extracted_data={"309_nr_1": {"has_price_increase": False}},
        )
        contract_result = aggregate_results([clause_result])
        assert contract_result.disclaimer == AGB_DISCLAIMER


class TestP1KnowledgeBaseVersion:
    """Test that knowledge_base_version is populated in results."""

    def test_kb_version_in_clause_result(self):
        """ClauseCheckResult should have KB version from prohibitions.json."""
        result = check_clause_with_data(
            clause_text="Test clause",
            extracted_data={"309_nr_1": {"has_price_increase": False}},
        )
        assert result.knowledge_base_version != ""
        assert result.knowledge_base_version == "1.0.0"

    def test_kb_version_in_contract_result(self):
        """ContractCheckResult should have KB version."""
        clause_result = check_clause_with_data(
            clause_text="Test clause",
            extracted_data={"309_nr_1": {"has_price_increase": False}},
        )
        contract_result = aggregate_results([clause_result])
        assert contract_result.knowledge_base_version == "1.0.0"


class TestP1RequiredParameters:
    """Test REQUIRED_PARAMETERS dict existence and coverage."""

    def test_required_parameters_exists(self):
        """REQUIRED_PARAMETERS dict must exist with all 17 prohibition IDs."""
        assert isinstance(REQUIRED_PARAMETERS, dict)
        expected_keys = {
            "309_nr_1", "309_nr_2", "309_nr_3", "309_nr_4",
            "309_nr_5", "309_nr_6", "309_nr_7", "309_nr_8a",
            "309_nr_8b", "309_nr_9", "309_nr_10", "309_nr_11",
            "309_nr_12", "309_nr_13", "309_nr_14", "309_nr_15",
            "309_nr_16",
        }
        assert set(REQUIRED_PARAMETERS.keys()) == expected_keys

    def test_all_required_parameters_are_lists(self):
        """Each value in REQUIRED_PARAMETERS must be a non-empty list of strings."""
        for key, params in REQUIRED_PARAMETERS.items():
            assert isinstance(params, list), f"{key} params must be a list"
            assert len(params) > 0, f"{key} must have at least one required parameter"
            for p in params:
                assert isinstance(p, str), f"{key} parameter '{p}' must be a string"

    def test_8a_required_params_include_goods_condition(self):
        """§ 309 Nr. 8a required params must include goods_condition."""
        assert "goods_condition" in REQUIRED_PARAMETERS["309_nr_8a"]

    def test_7_required_params_include_personal_injury(self):
        """§ 309 Nr. 7 required params must include excludes_personal_injury."""
        assert "excludes_personal_injury" in REQUIRED_PARAMETERS["309_nr_7"]


class TestP1SoweitGesetzlichZulaessig:
    """Test that 'soweit gesetzlich zulässig' detection works."""

    def test_soweit_annotation_on_void_result(self):
        """A VOID result on a clause containing 'soweit gesetzlich zulässig'
        should include a note that the savings clause doesn't cure the violation."""
        clause_text = (
            "Mängelansprüche verjähren in 6 Monaten ab Übergabe, "
            "soweit gesetzlich zulässig."
        )
        result = check_clause_with_data(
            clause_text=clause_text,
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6,
                }
            },
        )
        assert result.overall_status == ComplianceStatus.VOID
        void_result = result.violations[0]
        assert "soweit gesetzlich zulässig" in void_result.reason_en.lower() or \
               "savings clause" in void_result.reason_en.lower()

    def test_no_soweit_annotation_on_clean_clause(self):
        """A clause without 'soweit gesetzlich zulässig' should not get the annotation."""
        clause_text = "Mängelansprüche verjähren in 6 Monaten ab Übergabe."
        result = check_clause_with_data(
            clause_text=clause_text,
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6,
                }
            },
        )
        assert result.overall_status == ComplianceStatus.VOID
        void_result = result.violations[0]
        assert "savings clause" not in void_result.reason_en.lower()


class TestP1DataCoercionFailure:
    """Test that invalid extracted data produces NEEDS_REVIEW, not silent failure."""

    def test_invalid_data_produces_needs_review(self):
        """If extracted data can't be coerced to the model, result should be NEEDS_REVIEW."""
        result = check_clause_with_data(
            clause_text="Test clause",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "INVALID_TYPE",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": "not_a_number",
                }
            },
        )
        assert len(result.needs_review) >= 1
        coercion_review = [r for r in result.needs_review if "coercion" in (r.needs_review_reason or "").lower()]
        assert len(coercion_review) >= 1


class TestP1ProhibitionVersions:
    """Test that prohibition objects in JSON have version fields."""

    def test_all_prohibitions_have_version(self):
        """Every prohibition in prohibitions.json must have a version field."""
        import json
        from pathlib import Path

        kb_path = Path(__file__).parent.parent / "silent_law" / "knowledge" / "prohibitions.json"
        with open(kb_path, encoding="utf-8") as f:
            data = json.load(f)

        for p in data["prohibitions"]:
            assert "version" in p, f"Prohibition {p['id']} must have a version field"
            assert p["version"] == "1.0.0", f"Prohibition {p['id']} version should be 1.0.0"

    def test_schema_version_exists(self):
        """prohibitions.json must have a root-level schema_version."""
        import json
        from pathlib import Path

        kb_path = Path(__file__).parent.parent / "silent_law" / "knowledge" / "prohibitions.json"
        with open(kb_path, encoding="utf-8") as f:
            data = json.load(f)

        assert "schema_version" in data
        assert data["schema_version"] == "1.0.0"


# ─── P1 Phase 3 Additions — GoodsCondition & REQUIRED_PARAMETERS ────────────

class TestGoodsConditionEnum:
    """Test that GoodsCondition enum works correctly in warranty validation."""

    def test_goods_condition_new_24_month_floor(self):
        """GoodsCondition.NEW → 24 month floor in B2C."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            goods_condition=GoodsCondition.NEW,
            limitation_period_months=12.0,
        )
        from silent_law.validation.validators import check_309_nr_8a
        results = check_309_nr_8a(data, "12 Monate Gewährleistung.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) >= 1
        ff = next(r for r in void_results if r.sub_provision_id == "309_nr_8a_ff")
        assert ff.threshold_applied["minimum_months"] == 24.0

    def test_goods_condition_used_12_month_floor(self):
        """GoodsCondition.USED → 12 month floor in B2C."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            goods_condition=GoodsCondition.USED,
            limitation_period_months=12.0,
        )
        from silent_law.validation.validators import check_309_nr_8a
        results = check_309_nr_8a(data, "12 Monate Gewährleistung (gebraucht).")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) == 0

    def test_goods_condition_unknown_needs_review(self):
        """GoodsCondition.UNKNOWN → NEEDS_REVIEW (can't determine threshold)."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            goods_condition=GoodsCondition.UNKNOWN,
            limitation_period_months=12.0,
        )
        from silent_law.validation.validators import check_309_nr_8a
        results = check_309_nr_8a(data, "12 Monate Gewährleistung.")
        review_results = [r for r in results if r.status == ComplianceStatus.NEEDS_REVIEW]
        assert len(review_results) >= 1
        assert "goods" in review_results[0].needs_review_reason.lower()

    def test_backward_compat_is_used_goods_true(self):
        """is_used_goods=True with default goods_condition → treated as USED."""
        data = WarrantyClauseData(
            contract_type=ContractType.KAUFVERTRAG,
            is_b2c=True,
            is_used_goods=True,
            limitation_period_months=12.0,
        )
        from silent_law.validation.validators import check_309_nr_8a
        results = check_309_nr_8a(data, "12 Monate Gewährleistung.")
        void_results = [r for r in results if r.status == ComplianceStatus.VOID]
        assert len(void_results) == 0


class TestRequiredParametersEnforcement:
    """Test that REQUIRED_PARAMETERS enforcement works in checker.py."""

    def test_missing_required_param_produces_needs_review(self):
        """Missing limitation_period_months for 8a → NEEDS_REVIEW from enforcement."""
        result = check_clause_with_data(
            clause_text="Gewährleistung nach unseren Bedingungen.",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": None,
                }
            },
        )
        assert len(result.needs_review) >= 1
        has_missing_param = any(
            "missing required" in (r.needs_review_reason or "").lower()
            for r in result.needs_review
        )
        assert has_missing_param

    def test_all_required_params_present_proceeds(self):
        """All required params present → validation proceeds normally."""
        result = check_clause_with_data(
            clause_text="Mängelansprüche verjähren in 6 Monaten.",
            extracted_data={
                "309_nr_8a": {
                    "contract_type": "Kaufvertrag",
                    "is_b2c": True,
                    "goods_condition": "new",
                    "limitation_period_months": 6.0,
                }
            },
        )
        assert result.overall_status == ComplianceStatus.VOID
