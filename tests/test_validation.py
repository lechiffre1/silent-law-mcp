"""
Unit tests for § 309 BGB deterministic validators.

Each test covers:
1. A clear VOID case (violation detected)
2. A clear VALID case (no violation)
3. Edge cases and NEEDS_REVIEW scenarios where applicable

Naming convention: test_<prohibition>_<scenario>
"""

import pytest
from silent_law.validation.models import ComplianceStatus, ContractType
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
            is_used_goods=False,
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
            is_used_goods=False,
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
            is_used_goods=False,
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
            is_used_goods=True,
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
            is_used_goods=True,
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
            is_used_goods=False,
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
