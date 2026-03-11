# Copyright 2026 Jasper Michieka
# Licensed under the Apache License, Version 2.0
# See LICENSE file for details

"""
Deterministic validation functions for § 309 BGB prohibitions.

Architecture principle: These functions receive structured data extracted by the LLM
and make compliance determinations without any LLM involvement. The compliance
determination is always deterministic — if/else logic against statute, never a
language model call.

Each function signature: check_<prohibition>(data) -> ValidationResult

All thresholds derive from the knowledge base JSON; hardcoded values here are
a deliberate architectural choice — they must match the statute exactly and
are verified against prohibitions.json.
"""

import json
from pathlib import Path
from .models import (
    ValidationResult, ComplianceStatus,
    PriceClauseData, NachfristClauseData, SetOffClauseData,
    MahnungClauseData, LumpSumDamagesClauseData, ContractualPenaltyClauseData,
    LiabilityClauseData, WarrantyClauseData, DurationClauseData,
    PartySubstitutionClauseData, AgentLiabilityClauseData, ProofBurdenClauseData,
    NoticeFormClauseData, DeemedReceiptClauseData, AssignmentClauseData,
    RetentionClauseData, ContractType, GoodsCondition,
)

# Load substitution rules once at module level
_KB_DIR = Path(__file__).parent.parent / "knowledge"
_substitutions: dict = {}
_prohibitions: dict = {}

def _load_knowledge_base() -> None:
    global _substitutions, _prohibitions
    if not _substitutions:
        with open(_KB_DIR / "substitutions.json", encoding="utf-8") as f:
            data = json.load(f)
            _substitutions = {s["prohibition_id"]: s for s in data["substitutions"]}
    if not _prohibitions:
        with open(_KB_DIR / "prohibitions.json", encoding="utf-8") as f:
            data = json.load(f)
            _prohibitions = {p["id"]: p for p in data["prohibitions"]}

def _get_substitution(prohibition_id: str) -> tuple[str, str, str]:
    """Return (statute, effect_de, effect_en) for a prohibition."""
    _load_knowledge_base()
    sub = _substitutions.get(prohibition_id, {})
    rule = sub.get("substitution_rule", {})
    return (
        rule.get("statute", "§ 306 Abs. 2 BGB"),
        rule.get("practical_effect_de", "Es gilt das dispositive Gesetzesrecht."),
        rule.get("practical_effect_en", "Statutory default law applies."),
    )


# ─── § 309 Nr. 1 — Kurzfristige Preiserhöhungen ─────────────────────────────

def check_309_nr_1(data: PriceClauseData, clause_text: str = "") -> ValidationResult:
    """Check § 309 Nr. 1 BGB: Short-term price increases."""
    _load_knowledge_base()
    pid = "309_nr_1"

    if not data.has_price_increase:
        return ValidationResult(
            status=ComplianceStatus.VALID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 1 BGB",
            clause_text=clause_text,
            checks_performed=["price_increase_check: no price increase clause detected"],
        )

    if data.increase_window_months is None:
        return ValidationResult(
            status=ComplianceStatus.NEEDS_REVIEW,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 1 BGB",
            clause_text=clause_text,
            needs_review_reason="Clause contains price increase language but the effective date/window could not be extracted. Manual review required.",
            confidence=0.4,
            checks_performed=["price_increase_check: increase detected but window not extractable"],
        )

    statute, eff_de, eff_en = _get_substitution(pid)

    if data.increase_window_months < 4:
        return ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 1 BGB",
            sub_provision_id="309_nr_1_main",
            clause_text=clause_text,
            reason_de=(
                f"Die Klausel ermöglicht eine Preiserhöhung {data.increase_window_months:.1f} Monate "
                f"nach Vertragsschluss. § 309 Nr. 1 BGB verbietet Preiserhöhungen innerhalb von 4 Monaten."
            ),
            reason_en=(
                f"The clause allows a price increase {data.increase_window_months:.1f} months after "
                f"contract conclusion. § 309 Nr. 1 BGB prohibits price increases within 4 months."
            ),
            extracted_value={"increase_window_months": data.increase_window_months},
            threshold_applied={"minimum_months_before_increase": 4},
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="HIGH",
            checks_performed=[f"price_increase_check: {data.increase_window_months:.1f} months < 4 month minimum"],
        )

    return ValidationResult(
        status=ComplianceStatus.VALID,
        prohibition_id=pid,
        paragraph="§ 309 Nr. 1 BGB",
        clause_text=clause_text,
        checks_performed=[f"price_increase_check: {data.increase_window_months:.1f} months >= 4 month minimum"],
    )


# ─── § 309 Nr. 2 — Nachfrist ─────────────────────────────────────────────────

def check_309_nr_2(data: NachfristClauseData, clause_text: str = "") -> ValidationResult:
    """Check § 309 Nr. 2 BGB: Extension of time / additional period for performance."""
    _load_knowledge_base()
    pid = "309_nr_2"

    if not data.modifies_nachfrist:
        return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                                paragraph="§ 309 Nr. 2 BGB", clause_text=clause_text,
                                checks_performed=["nachfrist_check: clause does not modify Nachfrist rules"])

    # Needs evaluative judgment if no concrete period
    if data.nachfrist_weeks is None:
        return ValidationResult(
            status=ComplianceStatus.NEEDS_REVIEW,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 2 BGB",
            clause_text=clause_text,
            needs_review_reason="Clause modifies Nachfrist rules but specific period could not be extracted. Evaluate reasonableness.",
            confidence=0.5,
            checks_performed=["nachfrist_check: Nachfrist modified but period not extractable"],
        )

    statute, eff_de, eff_en = _get_substitution(pid)

    # Extremely long Nachfrist (> 8 weeks) is void; shorter periods are NEEDS_REVIEW
    if data.nachfrist_weeks > 8:
        return ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 2 BGB",
            sub_provision_id="309_nr_2a",
            clause_text=clause_text,
            reason_de=f"Eine Nachfrist von {data.nachfrist_weeks:.0f} Wochen ist unangemessen lang (§ 309 Nr. 2 BGB).",
            reason_en=f"A Nachfrist of {data.nachfrist_weeks:.0f} weeks is unreasonably long (§ 309 Nr. 2 BGB).",
            extracted_value={"nachfrist_weeks": data.nachfrist_weeks},
            threshold_applied={"typical_max_weeks": 8},
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="MEDIUM",
            checks_performed=[f"nachfrist_check: {data.nachfrist_weeks:.0f} weeks > 8 week threshold"],
        )
    elif data.nachfrist_weeks > 4:
        return ValidationResult(
            status=ComplianceStatus.NEEDS_REVIEW,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 2 BGB",
            clause_text=clause_text,
            needs_review_reason=f"Nachfrist of {data.nachfrist_weeks:.0f} weeks may be unreasonably long depending on context. Evaluate against transaction type.",
            confidence=0.6,
            checks_performed=[f"nachfrist_check: {data.nachfrist_weeks:.0f} weeks in borderline range (4-8 weeks)"],
        )

    return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                            paragraph="§ 309 Nr. 2 BGB", clause_text=clause_text,
                            checks_performed=[f"nachfrist_check: {data.nachfrist_weeks:.0f} weeks <= 4 weeks (reasonable)"])


# ─── § 309 Nr. 3 — Aufrechnungsverbot ───────────────────────────────────────

def check_309_nr_3(data: SetOffClauseData, clause_text: str = "") -> ValidationResult:
    """Check § 309 Nr. 3 BGB: Prohibition of set-off."""
    _load_knowledge_base()
    pid = "309_nr_3"

    if not data.excludes_set_off:
        return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                                paragraph="§ 309 Nr. 3 BGB", clause_text=clause_text,
                                checks_performed=["set_off_check: no set-off exclusion detected"])

    # Excluding set-off ONLY for disputed/not-legally-established claims is permissible
    if data.only_excludes_disputed:
        return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                                paragraph="§ 309 Nr. 3 BGB", clause_text=clause_text,
                                checks_performed=["set_off_check: set-off exclusion limited to disputed/not legally established claims (permissible under § 309 Nr. 3)"])

    statute, eff_de, eff_en = _get_substitution(pid)

    return ValidationResult(
        status=ComplianceStatus.VOID,
        prohibition_id=pid,
        paragraph="§ 309 Nr. 3 BGB",
        sub_provision_id="309_nr_3_main",
        clause_text=clause_text,
        reason_de=(
            "Die Klausel schließt das Aufrechnungsrecht des Vertragspartners auch für unbestrittene "
            "oder rechtskräftig festgestellte Forderungen aus (§ 309 Nr. 3 BGB)."
        ),
        reason_en=(
            "The clause excludes the counterparty's set-off right including for undisputed or "
            "legally established claims (§ 309 Nr. 3 BGB)."
        ),
        extracted_value={"excludes_set_off": True, "only_excludes_disputed": False},
        substitution_rule=statute,
        substitution_effect_de=eff_de,
        substitution_effect_en=eff_en,
        severity="MEDIUM",
        checks_performed=["set_off_check: broad set-off exclusion includes undisputed claims"],
    )


# ─── § 309 Nr. 4 — Mahnung, Fristsetzung ────────────────────────────────────

def check_309_nr_4(data: MahnungClauseData, clause_text: str = "") -> ValidationResult:
    """Check § 309 Nr. 4 BGB: Warning / setting of deadlines."""
    _load_knowledge_base()
    pid = "309_nr_4"

    if not data.dispenses_with_mahnung and not data.dispenses_with_fristsetzung:
        return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                                paragraph="§ 309 Nr. 4 BGB", clause_text=clause_text,
                                checks_performed=["mahnung_fristsetzung_check: no waiver of Mahnung or Fristsetzung detected"])

    statute, eff_de, eff_en = _get_substitution(pid)
    dispensed = []
    if data.dispenses_with_mahnung:
        dispensed.append("Mahnung")
    if data.dispenses_with_fristsetzung:
        dispensed.append("Fristsetzung")
    dispensed_str = " und ".join(dispensed)

    return ValidationResult(
        status=ComplianceStatus.VOID,
        prohibition_id=pid,
        paragraph="§ 309 Nr. 4 BGB",
        sub_provision_id="309_nr_4_main",
        clause_text=clause_text,
        reason_de=f"Die Klausel entbindet den Verwender von der Pflicht zur {dispensed_str} (§ 309 Nr. 4 BGB).",
        reason_en=f"The clause releases the user from the obligation to provide {dispensed_str} (§ 309 Nr. 4 BGB).",
        extracted_value={"dispenses_with_mahnung": data.dispenses_with_mahnung,
                         "dispenses_with_fristsetzung": data.dispenses_with_fristsetzung},
        substitution_rule=statute,
        substitution_effect_de=eff_de,
        substitution_effect_en=eff_en,
        severity="MEDIUM",
        checks_performed=[f"mahnung_fristsetzung_check: clause dispenses with {dispensed_str}"],
    )


# ─── § 309 Nr. 5 — Pauschalisierung von Schadensersatzansprüchen ────────────

def check_309_nr_5(data: LumpSumDamagesClauseData, clause_text: str = "") -> ValidationResult:
    """Check § 309 Nr. 5 BGB: Lump-sum damages."""
    _load_knowledge_base()
    pid = "309_nr_5"

    if not data.has_lump_sum:
        return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                                paragraph="§ 309 Nr. 5 BGB", clause_text=clause_text,
                                checks_performed=["lump_sum_check: no lump-sum damage clause detected"])

    statute, eff_de, eff_en = _get_substitution(pid)

    # 5b: excluding proof of lower damage is always void
    if data.excludes_proof_of_lower_damage:
        return ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 5 BGB",
            sub_provision_id="309_nr_5b",
            clause_text=clause_text,
            reason_de="Die Klausel schließt den Nachweis aus, dass kein oder ein geringerer Schaden entstanden ist (§ 309 Nr. 5 lit. b BGB).",
            reason_en="The clause excludes proof that no damage or lesser damage occurred (§ 309 Nr. 5 lit. b BGB).",
            extracted_value={"excludes_proof_of_lower_damage": True},
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="HIGH",
            checks_performed=["lump_sum_check: excludes proof of lower/no damage (§ 309 Nr. 5 lit. b)"],
        )

    # 5a: lump sum > 10% of contract value is strongly indicative of exceeding typical damage
    if data.lump_sum_percentage is not None and data.lump_sum_percentage > 10.0:
        return ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 5 BGB",
            sub_provision_id="309_nr_5a",
            clause_text=clause_text,
            reason_de=(
                f"Die Schadensersatzpauschale von {data.lump_sum_percentage:.1f}% des Vertragswerts "
                f"übersteigt den typischerweise zu erwartenden Schaden (§ 309 Nr. 5 lit. a BGB)."
            ),
            reason_en=(
                f"The lump-sum damages of {data.lump_sum_percentage:.1f}% of contract value "
                f"exceed typically expected damage (§ 309 Nr. 5 lit. a BGB)."
            ),
            extracted_value={"lump_sum_percentage": data.lump_sum_percentage},
            threshold_applied={"typical_maximum_percentage": 10.0},
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="HIGH",
            checks_performed=[f"lump_sum_check: {data.lump_sum_percentage:.1f}% exceeds 10% typical damage threshold"],
        )

    # If lump sum exists but percentage unknown, flag for review
    if data.lump_sum_percentage is None and data.lump_sum_amount is None:
        return ValidationResult(
            status=ComplianceStatus.NEEDS_REVIEW,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 5 BGB",
            clause_text=clause_text,
            needs_review_reason="Lump-sum damage clause found but amount/percentage could not be extracted. Verify against typical damage for this contract type.",
            confidence=0.5,
            checks_performed=["lump_sum_check: lump sum detected but amount not extractable"],
        )

    return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                            paragraph="§ 309 Nr. 5 BGB", clause_text=clause_text,
                            checks_performed=["lump_sum_check: lump sum within typical damage range"])


# ─── § 309 Nr. 6 — Vertragsstrafe ───────────────────────────────────────────

def check_309_nr_6(data: ContractualPenaltyClauseData, clause_text: str = "") -> ValidationResult:
    """Check § 309 Nr. 6 BGB: Contractual penalty."""
    _load_knowledge_base()
    pid = "309_nr_6"

    if not data.has_penalty:
        return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                                paragraph="§ 309 Nr. 6 BGB", clause_text=clause_text,
                                checks_performed=["penalty_check: no contractual penalty clause detected"])

    statute, eff_de, eff_en = _get_substitution(pid)

    if data.applies_to_non_acceptance or data.applies_to_late_payment:
        trigger = []
        if data.applies_to_non_acceptance:
            trigger.append("Nichtannahme der Leistung (non-acceptance)")
        if data.applies_to_late_payment:
            trigger.append("Zahlungsverzug (late payment)")

        return ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 6 BGB",
            sub_provision_id="309_nr_6_main",
            clause_text=clause_text,
            reason_de=f"Die Vertragsstrafenklausel gilt für: {', '.join(trigger)}. Dies ist nach § 309 Nr. 6 BGB in AGB unzulässig.",
            reason_en=f"The contractual penalty applies to: {', '.join(trigger)}. This is impermissible in AGB under § 309 Nr. 6 BGB.",
            extracted_value={"applies_to_non_acceptance": data.applies_to_non_acceptance,
                             "applies_to_late_payment": data.applies_to_late_payment},
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="HIGH",
            checks_performed=[f"penalty_check: penalty applies to {', '.join(trigger)}"],
        )

    return ValidationResult(status=ComplianceStatus.NEEDS_REVIEW, prohibition_id=pid,
                            paragraph="§ 309 Nr. 6 BGB", clause_text=clause_text,
                            needs_review_reason="Contractual penalty clause found but trigger could not be determined. Verify trigger.",
                            confidence=0.5,
                            checks_performed=["penalty_check: penalty detected but trigger not determinable"])


# ─── § 309 Nr. 7 — Haftungsausschluss ───────────────────────────────────────

def check_309_nr_7(data: LiabilityClauseData, clause_text: str = "") -> list[ValidationResult]:
    """Check § 309 Nr. 7 BGB: Liability exclusion. Returns list (may have multiple violations)."""
    _load_knowledge_base()
    pid = "309_nr_7"
    results = []

    if not data.excludes_liability and not data.limits_liability:
        return [ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                                 paragraph="§ 309 Nr. 7 BGB", clause_text=clause_text,
                                 checks_performed=["liability_check: no liability exclusion or limitation detected"])]

    statute, eff_de, eff_en = _get_substitution(pid)

    # 7a: Personal injury — ABSOLUTE prohibition
    if data.excludes_personal_injury:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 7 BGB",
            sub_provision_id="309_nr_7a",
            clause_text=clause_text,
            reason_de=(
                "Die Klausel schließt oder beschränkt die Haftung für Schäden aus der Verletzung "
                "von Leben, Körper oder Gesundheit. Dies ist absolut unzulässig (§ 309 Nr. 7 lit. a BGB)."
            ),
            reason_en=(
                "The clause excludes or limits liability for damages from injury to life, body, or health. "
                "This is an absolute prohibition (§ 309 Nr. 7 lit. a BGB)."
            ),
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="HIGH",
            checks_performed=["liability_check: excludes liability for personal injury (Leben/Körper/Gesundheit)"],
        ))

    # 7b: Gross negligence / intent
    if data.excludes_gross_negligence or data.excludes_intent:
        fault = []
        if data.excludes_intent:
            fault.append("Vorsatz (intent)")
        if data.excludes_gross_negligence:
            fault.append("grobe Fahrlässigkeit (gross negligence)")

        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 7 BGB",
            sub_provision_id="309_nr_7b",
            clause_text=clause_text,
            reason_de=f"Die Klausel schließt die Haftung für {', '.join(fault)} aus (§ 309 Nr. 7 lit. b BGB).",
            reason_en=f"The clause excludes liability for {', '.join(fault)} (§ 309 Nr. 7 lit. b BGB).",
            extracted_value={"excludes_gross_negligence": data.excludes_gross_negligence,
                             "excludes_intent": data.excludes_intent},
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="HIGH",
            checks_performed=[f"liability_check: excludes liability for {', '.join(fault)}"],
        ))

    # Broad liability exclusion without specifics — needs review
    if not results and (data.excludes_liability or data.limits_liability):
        results.append(ValidationResult(
            status=ComplianceStatus.NEEDS_REVIEW,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 7 BGB",
            clause_text=clause_text,
            needs_review_reason=(
                "Liability exclusion/limitation clause found. Could not determine whether it covers "
                "personal injury (7a) or gross negligence/intent (7b). Manual review required."
            ),
            confidence=0.4,
            checks_performed=["liability_check: liability exclusion detected but scope (personal injury/gross negligence) unclear"],
        ))

    return results if results else [ValidationResult(
        status=ComplianceStatus.VALID, prohibition_id=pid,
        paragraph="§ 309 Nr. 7 BGB", clause_text=clause_text,
        checks_performed=["liability_check: liability clause checked, no § 309 Nr. 7 violation"])]


# ─── § 309 Nr. 8a — Mängelrechte bei Kaufverträgen ──────────────────────────

def check_309_nr_8a(data: WarrantyClauseData, clause_text: str = "") -> list[ValidationResult]:
    """Check § 309 Nr. 8a BGB: Defect rights in sales contracts."""
    _load_knowledge_base()
    pid = "309_nr_8a"
    results = []

    if data.contract_type not in (ContractType.KAUFVERTRAG, ContractType.UNKNOWN):
        return [ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                                 paragraph="§ 309 Nr. 8a BGB", clause_text=clause_text,
                                 checks_performed=["warranty_sales_check: not a Kaufvertrag, § 309 Nr. 8a not applicable"])]

    statute, eff_de, eff_en = _get_substitution(pid)

    # 8a-aa: Exclusion of defect claims
    if data.excludes_defect_claims:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 8a BGB",
            sub_provision_id="309_nr_8a_aa",
            clause_text=clause_text,
            reason_de="Die Klausel schließt Mängelrechte des Käufers insgesamt oder wesentlich aus (§ 309 Nr. 8a lit. aa BGB).",
            reason_en="The clause excludes the buyer's defect rights as a whole or substantially (§ 309 Nr. 8a lit. aa BGB).",
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="HIGH",
            checks_performed=["warranty_sales_check: broad exclusion of defect claims (lit. aa)"],
        ))

    # 8a-bb: Limiting to third-party warranty only
    if data.limits_to_third_party_warranty:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 8a BGB",
            sub_provision_id="309_nr_8a_bb",
            clause_text=clause_text,
            reason_de="Die Klausel beschränkt Mängelrechte auf Ansprüche gegen Dritte (z.B. nur Herstellergarantie) (§ 309 Nr. 8a lit. bb BGB).",
            reason_en="The clause restricts defect rights to claims against third parties only (e.g., manufacturer warranty) (§ 309 Nr. 8a lit. bb BGB).",
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="HIGH",
            checks_performed=["warranty_sales_check: defect rights restricted to third-party warranty (lit. bb)"],
        ))

    # 8a-ee: Exclusion of buyer's right to Rücktritt or Minderung
    if data.minderung_excluded or data.ruecktritt_excluded:
        excluded_rights = []
        if data.ruecktritt_excluded:
            excluded_rights.append("Rücktritt (withdrawal)")
        if data.minderung_excluded:
            excluded_rights.append("Minderung (price reduction)")
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 8a BGB",
            sub_provision_id="309_nr_8a_ee",
            clause_text=clause_text,
            reason_de=(
                f"Die Klausel schließt das Recht des Käufers auf {', '.join(excluded_rights)} aus "
                f"(§ 309 Nr. 8a lit. ee BGB)."
            ),
            reason_en=(
                f"The clause excludes the buyer's right to {', '.join(excluded_rights)} "
                f"(§ 309 Nr. 8a lit. ee BGB)."
            ),
            extracted_value={"ruecktritt_excluded": data.ruecktritt_excluded,
                             "minderung_excluded": data.minderung_excluded},
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="HIGH",
            checks_performed=[f"warranty_sales_check: excludes {', '.join(excluded_rights)} (lit. ee)"],
        ))

    # 8a-ff: Limitation period — THE KEY THRESHOLD CHECK
    if data.limitation_period_months is not None:
        # Resolve goods condition: prefer goods_condition enum, fall back to is_used_goods bool
        effective_condition = data.goods_condition
        if effective_condition == GoodsCondition.NEW and data.is_used_goods:
            effective_condition = GoodsCondition.USED

        if effective_condition == GoodsCondition.UNKNOWN:
            results.append(ValidationResult(
                status=ComplianceStatus.NEEDS_REVIEW,
                prohibition_id=pid,
                paragraph="§ 309 Nr. 8a BGB",
                sub_provision_id="309_nr_8a_ff",
                clause_text=clause_text,
                needs_review_reason=(
                    f"Limitation period is {data.limitation_period_months:.0f} month(s), but goods "
                    f"condition (new/used) could not be determined. Statutory minimum depends on "
                    f"goods condition: 24 months for new goods, 12 months for used goods (B2C). "
                    f"Manual review required."
                ),
                confidence=0.5,
                checks_performed=["warranty_sales_check: limitation period extracted but goods_condition unknown"],
            ))
        else:
            if data.is_b2c:
                is_used = (effective_condition == GoodsCondition.USED)
                minimum = 12.0 if is_used else 24.0
                goods_type = "gebrauchte Waren (used goods)" if is_used else "Neuwaren (new goods)"
                statutory_ref = "§ 438 Abs. 1 Nr. 3 BGB"
            else:
                minimum = 12.0
                goods_type = "Waren (goods)"
                statutory_ref = "§ 438 Abs. 1 Nr. 3 BGB (B2B, via Indizwirkung § 307 BGB)"

            if data.limitation_period_months < minimum:
                results.append(ValidationResult(
                    status=ComplianceStatus.VOID,
                    prohibition_id=pid,
                    paragraph="§ 309 Nr. 8a BGB",
                    sub_provision_id="309_nr_8a_ff",
                    clause_text=clause_text,
                    reason_de=(
                        f"Die vereinbarte Verjährungsfrist von {data.limitation_period_months:.0f} Monat(en) für "
                        f"Mängelansprüche bei {goods_type} unterschreitet das gesetzliche Minimum von "
                        f"{minimum:.0f} Monaten ({statutory_ref}) — § 309 Nr. 8a lit. ff BGB."
                    ),
                    reason_en=(
                        f"The agreed limitation period of {data.limitation_period_months:.0f} month(s) for "
                        f"defect claims on {goods_type} is below the statutory minimum of "
                        f"{minimum:.0f} months ({statutory_ref}) — § 309 Nr. 8a lit. ff BGB."
                    ),
                    extracted_value={"limitation_period_months": data.limitation_period_months,
                                     "goods_condition": effective_condition.value,
                                     "is_b2c": data.is_b2c,
                                     "b2b_indizwirkung": not data.is_b2c},
                    threshold_applied={"minimum_months": minimum, "statutory_reference": statutory_ref},
                    substitution_rule=statute,
                    substitution_effect_de=f"Es gilt die gesetzliche Verjährungsfrist von {minimum:.0f} Monaten ({statutory_ref}).",
                    substitution_effect_en=f"The statutory limitation period of {minimum:.0f} months applies ({statutory_ref}).",
                    severity="HIGH",
                    checks_performed=[f"warranty_sales_check: {data.limitation_period_months:.0f} months < {minimum:.0f} month minimum for {goods_type} (lit. ff)"],
                ))

    # 8a-dd: Nacherfüllung conditioned on payment
    if data.nacherfuellung_conditioned_on_payment:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 8a BGB",
            sub_provision_id="309_nr_8a_dd",
            clause_text=clause_text,
            reason_de="Die Klausel macht die Nacherfüllung von einer Zahlung abhängig oder erschwert sie (§ 309 Nr. 8a lit. dd BGB).",
            reason_en="The clause conditions subsequent performance (Nacherfüllung) on payment or makes it more onerous (§ 309 Nr. 8a lit. dd BGB).",
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="MEDIUM",
            checks_performed=["warranty_sales_check: Nacherfüllung conditioned on payment (lit. dd)"],
        ))

    return results if results else [ValidationResult(
        status=ComplianceStatus.VALID, prohibition_id=pid,
        paragraph="§ 309 Nr. 8a BGB", clause_text=clause_text,
        checks_performed=["warranty_sales_check: all sub-checks passed (aa, bb, ee, ff, dd)"])]


# ─── § 309 Nr. 8b — Mängelrechte bei Werkverträgen ──────────────────────────

def check_309_nr_8b(data: WarrantyClauseData, clause_text: str = "") -> list[ValidationResult]:
    """Check § 309 Nr. 8b BGB: Defect rights in works contracts."""
    _load_knowledge_base()
    pid = "309_nr_8b"
    results = []

    if data.contract_type not in (ContractType.WERKVERTRAG, ContractType.UNKNOWN):
        return [ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                                 paragraph="§ 309 Nr. 8b BGB", clause_text=clause_text,
                                 checks_performed=["warranty_works_check: not a Werkvertrag, § 309 Nr. 8b not applicable"])]

    statute, eff_de, eff_en = _get_substitution(pid)

    if data.excludes_defect_claims:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 8b BGB",
            sub_provision_id="309_nr_8b_aa",
            clause_text=clause_text,
            reason_de="Die Klausel schließt Mängelansprüche des Bestellers aus oder beschränkt sie auf Ansprüche gegen Dritte (§ 309 Nr. 8b lit. aa BGB).",
            reason_en="The clause excludes the client's defect claims or restricts them to claims against third parties (§ 309 Nr. 8b lit. aa BGB).",
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="HIGH",
            checks_performed=["warranty_works_check: broad exclusion of defect claims (lit. aa)"],
        ))

    if data.minderung_excluded and data.ruecktritt_excluded:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 8b BGB",
            sub_provision_id="309_nr_8b_bb",
            clause_text=clause_text,
            reason_de="Die Klausel schränkt Mängelrechte auf Nacherfüllung ein und schließt sowohl Minderung als auch Rücktritt aus (§ 309 Nr. 8b lit. bb BGB).",
            reason_en="The clause limits defect rights to subsequent performance only, excluding both price reduction and withdrawal (§ 309 Nr. 8b lit. bb BGB).",
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="HIGH",
            checks_performed=["warranty_works_check: defect rights limited to Nacherfüllung, excluding Minderung and Rücktritt (lit. bb)"],
        ))

    if data.nacherfuellung_costs_excluded:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 8b BGB",
            sub_provision_id="309_nr_8b_cc",
            clause_text=clause_text,
            reason_de="Die Klausel schließt die Pflicht zur Übernahme der Kosten der Nacherfüllung aus (§ 309 Nr. 8b lit. cc BGB).",
            reason_en="The clause excludes the obligation to bear costs of subsequent performance (§ 309 Nr. 8b lit. cc BGB).",
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="MEDIUM",
            checks_performed=["warranty_works_check: excludes Nacherfüllung cost obligation (lit. cc)"],
        ))

    # Limitation period for works contract
    if data.limitation_period_months is not None and data.limitation_period_months < 12:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 8b BGB",
            sub_provision_id="309_nr_8b_ee",
            clause_text=clause_text,
            reason_de=(
                f"Die vereinbarte Verjährungsfrist von {data.limitation_period_months:.0f} Monat(en) für "
                f"Werkmängelansprüche unterschreitet das gesetzliche Minimum von 12 Monaten (§ 634a BGB) "
                f"— § 309 Nr. 8b lit. ee BGB."
            ),
            reason_en=(
                f"The agreed limitation period of {data.limitation_period_months:.0f} month(s) for works "
                f"contract defect claims is below the statutory minimum of 12 months (§ 634a BGB) "
                f"— § 309 Nr. 8b lit. ee BGB."
            ),
            extracted_value={"limitation_period_months": data.limitation_period_months},
            threshold_applied={"minimum_months": 12, "statutory_reference": "§ 634a BGB"},
            substitution_rule=statute,
            substitution_effect_de="Es gilt die gesetzliche Verjährungsfrist nach § 634a BGB.",
            substitution_effect_en="The statutory limitation period under § 634a BGB applies.",
            severity="HIGH",
            checks_performed=[f"warranty_works_check: {data.limitation_period_months:.0f} months < 12 month minimum for Werkvertrag (lit. ee)"],
        ))

    return results if results else [ValidationResult(
        status=ComplianceStatus.VALID, prohibition_id=pid,
        paragraph="§ 309 Nr. 8b BGB", clause_text=clause_text,
        checks_performed=["warranty_works_check: all sub-checks passed (aa, bb, cc, ee)"])]


# ─── § 309 Nr. 9 — Laufzeit bei Dauerschuldverhältnissen ────────────────────

def check_309_nr_9(data: DurationClauseData, clause_text: str = "") -> list[ValidationResult]:
    """Check § 309 Nr. 9 BGB: Duration in continuing obligations."""
    _load_knowledge_base()
    pid = "309_nr_9"
    results = []

    statute, eff_de, eff_en = _get_substitution(pid)

    # 9a: Initial term > 24 months
    if data.initial_term_months is not None and data.initial_term_months > 24:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 9 BGB",
            sub_provision_id="309_nr_9a",
            clause_text=clause_text,
            reason_de=f"Die Vertragslaufzeit von {data.initial_term_months:.0f} Monaten überschreitet das gesetzliche Maximum von 24 Monaten (§ 309 Nr. 9 lit. a BGB).",
            reason_en=f"The initial contract term of {data.initial_term_months:.0f} months exceeds the statutory maximum of 24 months (§ 309 Nr. 9 lit. a BGB).",
            extracted_value={"initial_term_months": data.initial_term_months},
            threshold_applied={"maximum_months": 24},
            substitution_rule=statute,
            substitution_effect_de="Die Laufzeit wird auf 24 Monate begrenzt.",
            substitution_effect_en="The term is capped at 24 months.",
            severity="HIGH",
            checks_performed=[f"duration_check_9a: initial term {data.initial_term_months:.0f} months > 24 month max"],
        ))

    # 9b: Tacit extension > 12 months
    if data.tacit_extension_months is not None and data.tacit_extension_months > 12:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 9 BGB",
            sub_provision_id="309_nr_9b",
            clause_text=clause_text,
            reason_de=f"Die stillschweigende Verlängerung um {data.tacit_extension_months:.0f} Monate überschreitet das gesetzliche Maximum von 12 Monaten (§ 309 Nr. 9 lit. b BGB).",
            reason_en=f"The tacit extension of {data.tacit_extension_months:.0f} months exceeds the statutory maximum of 12 months (§ 309 Nr. 9 lit. b BGB).",
            extracted_value={"tacit_extension_months": data.tacit_extension_months},
            threshold_applied={"maximum_months": 12},
            substitution_rule=statute,
            substitution_effect_de="Die automatische Verlängerung wird auf 12 Monate begrenzt.",
            substitution_effect_en="The tacit extension is capped at 12 months.",
            severity="HIGH",
        ))

    # 9c: Notice period > 3 months
    if data.notice_period_months is not None and data.notice_period_months > 3:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 9 BGB",
            sub_provision_id="309_nr_9c",
            clause_text=clause_text,
            reason_de=f"Die Kündigungsfrist von {data.notice_period_months:.0f} Monaten überschreitet das gesetzliche Maximum von 3 Monaten (§ 309 Nr. 9 lit. c BGB).",
            reason_en=f"The notice period of {data.notice_period_months:.0f} months exceeds the statutory maximum of 3 months (§ 309 Nr. 9 lit. c BGB).",
            extracted_value={"notice_period_months": data.notice_period_months},
            threshold_applied={"maximum_months": 3},
            substitution_rule=statute,
            substitution_effect_de="Die Kündigungsfrist wird auf 3 Monate begrenzt.",
            substitution_effect_en="The notice period is capped at 3 months.",
            severity="HIGH",
        ))

    return results if results else [ValidationResult(
        status=ComplianceStatus.VALID, prohibition_id=pid,
        paragraph="§ 309 Nr. 9 BGB", clause_text=clause_text,
        checks_performed=["duration_check: all sub-checks passed (9a initial term, 9b extension, 9c notice period)"])]


# ─── § 309 Nr. 10 — Wechsel des Vertragspartners ────────────────────────────

def check_309_nr_10(data: PartySubstitutionClauseData, clause_text: str = "") -> ValidationResult:
    """Check § 309 Nr. 10 BGB: Change of contracting party."""
    _load_knowledge_base()
    pid = "309_nr_10"

    if not data.allows_substitution:
        return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                                paragraph="§ 309 Nr. 10 BGB", clause_text=clause_text,
                                checks_performed=["party_substitution_check: no party substitution clause detected"])

    if data.grants_withdrawal_right:
        return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                                paragraph="§ 309 Nr. 10 BGB", clause_text=clause_text,
                                checks_performed=["party_substitution_check: substitution allowed but withdrawal right granted (permissible)"])

    statute, eff_de, eff_en = _get_substitution(pid)

    return ValidationResult(
        status=ComplianceStatus.VOID,
        prohibition_id=pid,
        paragraph="§ 309 Nr. 10 BGB",
        sub_provision_id="309_nr_10_main",
        clause_text=clause_text,
        reason_de="Die Klausel erlaubt einen Vertragspartnerwechsel ohne Rücktrittsrecht des anderen Teils (§ 309 Nr. 10 BGB).",
        reason_en="The clause allows substitution of the contracting party without granting the other party a right of withdrawal (§ 309 Nr. 10 BGB).",
        extracted_value={"allows_substitution": True, "grants_withdrawal_right": False},
        substitution_rule=statute,
        substitution_effect_de=eff_de,
        substitution_effect_en=eff_en,
        severity="MEDIUM",
    )


# ─── § 309 Nr. 11 — Haftung des Abschlussvertreters ─────────────────────────

def check_309_nr_11(data: AgentLiabilityClauseData, clause_text: str = "") -> ValidationResult:
    """Check § 309 Nr. 11 BGB: Liability of the agent."""
    _load_knowledge_base()
    pid = "309_nr_11"

    if not data.imposes_agent_liability or not data.exceeds_statutory_liability:
        return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                                paragraph="§ 309 Nr. 11 BGB", clause_text=clause_text,
                                checks_performed=["agent_liability_check: no excessive agent liability detected"])

    statute, eff_de, eff_en = _get_substitution(pid)

    return ValidationResult(
        status=ComplianceStatus.VOID,
        prohibition_id=pid,
        paragraph="§ 309 Nr. 11 BGB",
        sub_provision_id="309_nr_11_main",
        clause_text=clause_text,
        reason_de="Die Klausel macht den Abschlussvertreter des anderen Teils über das gesetzliche Maß hinaus persönlich haftbar (§ 309 Nr. 11 BGB).",
        reason_en="The clause imposes personal liability on the counterparty's agent beyond statutory requirements (§ 309 Nr. 11 BGB).",
        substitution_rule=statute,
        substitution_effect_de=eff_de,
        substitution_effect_en=eff_en,
        severity="MEDIUM",
    )


# ─── § 309 Nr. 12 — Beweislast ───────────────────────────────────────────────

def check_309_nr_12(data: ProofBurdenClauseData, clause_text: str = "") -> ValidationResult:
    """Check § 309 Nr. 12 BGB: Burden of proof."""
    _load_knowledge_base()
    pid = "309_nr_12"

    statute, eff_de, eff_en = _get_substitution(pid)

    if data.has_confirmation_fiction:
        return ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 12 BGB",
            sub_provision_id="309_nr_12b",
            clause_text=clause_text,
            reason_de="Die Klausel enthält eine Bestätigungsfiktion zu Lasten des Vertragspartners (§ 309 Nr. 12 lit. b BGB).",
            reason_en="The clause contains a deemed confirmation to the counterparty's detriment (§ 309 Nr. 12 lit. b BGB).",
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="MEDIUM",
        )

    if data.shifts_burden_to_counterparty and data.for_matters_in_users_sphere:
        return ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 12 BGB",
            sub_provision_id="309_nr_12a",
            clause_text=clause_text,
            reason_de="Die Klausel verschiebt die Beweislast für Umstände im Verantwortungsbereich des Verwenders auf den Vertragspartner (§ 309 Nr. 12 lit. a BGB).",
            reason_en="The clause shifts the burden of proof for matters within the user's sphere of responsibility to the counterparty (§ 309 Nr. 12 lit. a BGB).",
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="MEDIUM",
        )

    if data.shifts_burden_to_counterparty and not data.for_matters_in_users_sphere:
        return ValidationResult(
            status=ComplianceStatus.NEEDS_REVIEW,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 12 BGB",
            clause_text=clause_text,
            needs_review_reason="Proof burden shift detected but it is unclear whether it concerns matters in the user's sphere of responsibility. Evaluate context.",
            confidence=0.5,
            checks_performed=["proof_burden_check: shift detected but sphere unclear"],
        )

    return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                            paragraph="§ 309 Nr. 12 BGB", clause_text=clause_text,
                            checks_performed=["proof_burden_check: no impermissible burden shift or confirmation fiction detected"])


# ─── § 309 Nr. 13 — Form von Anzeigen und Erklärungen ───────────────────────

def check_309_nr_13(data: NoticeFormClauseData, clause_text: str = "") -> ValidationResult:
    """Check § 309 Nr. 13 BGB: Form requirements for notices."""
    _load_knowledge_base()
    pid = "309_nr_13"

    if not data.requires_form:
        return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                                paragraph="§ 309 Nr. 13 BGB", clause_text=clause_text,
                                checks_performed=["notice_form_check: no form requirement detected"])

    statute, eff_de, eff_en = _get_substitution(pid)

    if data.requires_notarial_form or data.requires_registered_mail or data.requires_stricter_than_schriftform:
        strict_form = []
        if data.requires_notarial_form:
            strict_form.append("notarielle Form")
        if data.requires_registered_mail:
            strict_form.append("Einschreiben mit Rückschein")
        if not strict_form:
            strict_form.append("Form strenger als Schriftform")

        return ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 13 BGB",
            sub_provision_id="309_nr_13_main",
            clause_text=clause_text,
            reason_de=f"Die Klausel verlangt für Anzeigen/Erklärungen: {', '.join(strict_form)}. Dies ist strenger als die zulässige Schriftform (§ 309 Nr. 13 BGB).",
            reason_en=f"The clause requires for notices/declarations: {', '.join(strict_form)}. This is stricter than the permissible Schriftform (§ 309 Nr. 13 BGB).",
            extracted_value={"requires_notarial_form": data.requires_notarial_form,
                             "requires_registered_mail": data.requires_registered_mail},
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="LOW",
        )

    return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                            paragraph="§ 309 Nr. 13 BGB", clause_text=clause_text,
                            checks_performed=["notice_form_check: form required but not stricter than Schriftform (permissible)"])


# ─── § 309 Nr. 14 — Kein Zugang unter Fiktion ───────────────────────────────

def check_309_nr_14(data: DeemedReceiptClauseData, clause_text: str = "") -> list[ValidationResult]:
    """Check § 309 Nr. 14 BGB: No deemed receipt."""
    _load_knowledge_base()
    pid = "309_nr_14"
    results = []

    statute, eff_de, eff_en = _get_substitution(pid)

    if data.deems_receipt_of_user_declaration:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 14 BGB",
            sub_provision_id="309_nr_14a",
            clause_text=clause_text,
            reason_de="Die Klausel fingiert den Zugang von Erklärungen des Verwenders beim anderen Teil (§ 309 Nr. 14 lit. a BGB).",
            reason_en="The clause deems the user's declarations to have been received by the other party (§ 309 Nr. 14 lit. a BGB).",
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="MEDIUM",
        ))

    if data.deems_counterparty_declaration:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 14 BGB",
            sub_provision_id="309_nr_14b",
            clause_text=clause_text,
            reason_de="Die Klausel fingiert, dass Erklärungen des anderen Teils abgegeben oder nicht abgegeben wurden (§ 309 Nr. 14 lit. b BGB).",
            reason_en="The clause deems declarations by the counterparty to have been made or not made (§ 309 Nr. 14 lit. b BGB).",
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="MEDIUM",
        ))

    return results if results else [ValidationResult(
        status=ComplianceStatus.VALID, prohibition_id=pid,
        paragraph="§ 309 Nr. 14 BGB", clause_text=clause_text,
        checks_performed=["deemed_receipt_check: no deemed receipt fictions detected (14a user declarations, 14b counterparty declarations)"])]


# ─── § 309 Nr. 15 — Abtretungsausschluss ────────────────────────────────────

def check_309_nr_15(data: AssignmentClauseData, clause_text: str = "") -> ValidationResult:
    """Check § 309 Nr. 15 BGB: Exclusion of assignment."""
    _load_knowledge_base()
    pid = "309_nr_15"

    if not data.excludes_assignment and not data.restricts_assignment:
        return ValidationResult(status=ComplianceStatus.VALID, prohibition_id=pid,
                                paragraph="§ 309 Nr. 15 BGB", clause_text=clause_text,
                                checks_performed=["assignment_check: no assignment exclusion or restriction detected"])

    statute, eff_de, eff_en = _get_substitution(pid)

    if data.applies_to_monetary_claims:
        return ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 15 BGB",
            sub_provision_id="309_nr_15_main",
            clause_text=clause_text,
            reason_de="Die Klausel schließt oder beschränkt das Abtretungsrecht des Vertragspartners für Geldforderungen gegen den Verwender (§ 309 Nr. 15 BGB).",
            reason_en="The clause excludes or restricts the counterparty's right to assign monetary claims against the user (§ 309 Nr. 15 BGB).",
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="MEDIUM",
        )

    return ValidationResult(
        status=ComplianceStatus.NEEDS_REVIEW,
        prohibition_id=pid,
        paragraph="§ 309 Nr. 15 BGB",
        clause_text=clause_text,
        needs_review_reason="Assignment restriction found but unclear if it applies to monetary claims. Verify scope.",
        confidence=0.5,
        checks_performed=["assignment_check: restriction detected but monetary claim scope unclear"],
    )


# ─── § 309 Nr. 16 — Einschränkung der Zurückbehaltung ───────────────────────

def check_309_nr_16(data: RetentionClauseData, clause_text: str = "") -> list[ValidationResult]:
    """Check § 309 Nr. 16 BGB: Restriction of retention rights."""
    _load_knowledge_base()
    pid = "309_nr_16"
    results = []

    statute, eff_de, eff_en = _get_substitution(pid)

    if data.excludes_retention_right or data.restricts_retention_right:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 16 BGB",
            sub_provision_id="309_nr_16a",
            clause_text=clause_text,
            reason_de="Die Klausel schließt oder beschränkt das gesetzliche Zurückbehaltungsrecht des Vertragspartners nach § 273 BGB (§ 309 Nr. 16 lit. a BGB).",
            reason_en="The clause excludes or restricts the counterparty's statutory right of retention under § 273 BGB (§ 309 Nr. 16 lit. a BGB).",
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="MEDIUM",
        ))

    if data.imposes_advance_performance and data.advance_performance_without_security:
        results.append(ValidationResult(
            status=ComplianceStatus.VOID,
            prohibition_id=pid,
            paragraph="§ 309 Nr. 16 BGB",
            sub_provision_id="309_nr_16b",
            clause_text=clause_text,
            reason_de="Die Klausel verpflichtet den Vertragspartner zur Vorleistung ohne angemessene Gegenleistung oder Absicherung (§ 309 Nr. 16 lit. b BGB).",
            reason_en="The clause obligates the counterparty to advance performance without equivalent security or obligation (§ 309 Nr. 16 lit. b BGB).",
            substitution_rule=statute,
            substitution_effect_de=eff_de,
            substitution_effect_en=eff_en,
            severity="MEDIUM",
        ))

    return results if results else [ValidationResult(
        status=ComplianceStatus.VALID, prohibition_id=pid,
        paragraph="§ 309 Nr. 16 BGB", clause_text=clause_text,
        checks_performed=["retention_check: no retention right exclusion or advance performance obligation detected"])]
