"""Run full-corpus Silent Law benchmark on d4br4/agb-de.

This script performs a deterministic, auditable pipeline:
1) Pre-routing by functional legal/economic effect
2) Silent Law checker invocation for selected § 309 risk categories
3) JSONL output with one record per clause
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from datasets import load_dataset
from wrappers.mcp_server import check_clause


RISK_CATEGORIES = {
    "WARRANTY / DEFECT RIGHTS",
    "LIABILITY / DAMAGES",
    "PAYMENT DEFAULT / PENALTIES",
    "PRICING / PRICE MODIFICATION",
}

HARMLESS_TOPICS = {
    "personalData",
    "textStorage",
    "contractLanguage",
    "codeOfConduct",
    "description",
    "age",
}


def clean_text(text: str | None) -> str:
    """Normalize clause text into a single line."""
    return (text or "").replace("\r", " ").replace("\n", " ").strip()


def truncate_150(text: str) -> str:
    """Return first 150 characters for audit output."""
    return clean_text(text)[:150]


def parse_duration_months(text: str) -> float | None:
    """Extract the minimum duration mention from text in months."""
    matches: list[float] = []
    for match in re.finditer(r"(\d+[\.,]?\d*)\s*(monat(?:e|en)?|jahr(?:e|en)?)", text, flags=re.I):
        value = float(match.group(1).replace(",", "."))
        unit = match.group(2).lower()
        if unit.startswith("jahr"):
            value *= 12.0
        matches.append(value)
    return min(matches) if matches else None


def parse_percentage(text: str) -> float | None:
    """Extract first percentage mention if present."""
    match = re.search(r"(\d+[\.,]?\d*)\s*%", text)
    return float(match.group(1).replace(",", ".")) if match else None


def preroute(row: dict[str, Any]) -> tuple[str, str]:
    """Map clause to pre-routing category with one-sentence functional reason."""
    topics = set(row.get("topics") or [])
    subtopics = (row.get("subtopics") or "").lower()

    if "warranty" in topics:
        return (
            "WARRANTY / DEFECT RIGHTS",
            "The clause primarily alters statutory defect-right remedies or limitation periods available to the consumer.",
        )
    if "liability" in topics:
        return (
            "LIABILITY / DAMAGES",
            "The clause reallocates damage risk by excluding or limiting liability for provider-side fault.",
        )
    if "prices" in topics:
        return (
            "PRICING / PRICE MODIFICATION",
            "The clause changes what the consumer must pay through pricing terms or later price adjustments.",
        )
    if "payment" in topics:
        if any(key in subtopics for key in ("late", "fee", "restraint")):
            return (
                "PAYMENT DEFAULT / PENALTIES",
                "The clause imposes consequences for payment behavior and can increase consumer financial exposure on default.",
            )
        return (
            "PAYMENT DEFAULT / PENALTIES",
            "The clause governs payment obligations and can shift timing or enforcement burden onto the consumer.",
        )
    if "delivery" in topics:
        return (
            "DELIVERY / PERFORMANCE",
            "The clause mainly structures delivery/performance logistics rather than directly setting statutory § 309 risk terms.",
        )
    if "withdrawal" in topics:
        return (
            "CONTRACT DURATION / TERMINATION",
            "The clause mainly governs withdrawal or exit mechanics and therefore affects termination-related consumer rights.",
        )
    if topics & HARMLESS_TOPICS:
        return (
            "HARMLESS / OPERATIONAL / SAFETY",
            "The clause is predominantly operational or informational and does not directly reallocate core statutory risk categories.",
        )
    if "disposal" in topics:
        return (
            "HARMLESS / OPERATIONAL / SAFETY",
            "The clause concerns disposal or safety handling and not the statutory payment, liability, or warranty risk allocation.",
        )
    return (
        "OTHER (jurisdiction/applicability/formal terms)",
        "The clause is primarily formal or structural and does not map cleanly to core § 309 economic-risk categories.",
    )


def build_extracted_data(category: str, text: str) -> tuple[dict[str, Any] | None, float | None]:
    """Create deterministic extraction payload for checker input."""
    lower_text = text.lower()
    output: dict[str, Any] = {
        "scope_classification": {
            "scope": "IN_SCOPE_309",
            "confidence": 0.86,
            "reasoning": "Topic-based pre-routing mapped clause into a § 309-relevant risk family.",
            "statutory_pointers": ["§ 309 BGB"],
        }
    }

    if category == "WARRANTY / DEFECT RIGHTS":
        months = parse_duration_months(text)
        is_used = bool(re.search(r"gebraucht|used\s+goods|second\s*hand", lower_text))
        excludes_defect = bool(
            re.search(r"(gewährleist|gewahrleist|mängel|maengel).{0,30}(ausgeschlossen|entfällt|entfaellt|nicht)", lower_text)
        )
        limits_third_party = bool(re.search(r"(nur|ausschließ|ausschliess).{0,30}(herstellergarantie|dritt)", lower_text))
        excludes_minderung = bool(re.search(r"minderung.{0,20}(ausgeschlossen|entfällt|entfaellt|nicht)", lower_text))
        excludes_ruecktritt = bool(
            (re.search(r"rücktritt|ruecktritt", lower_text) is not None)
            and (re.search(r"ausgeschlossen|entfällt|entfaellt|nicht", lower_text) is not None)
        )
        payment_conditioned_nacherfuellung = bool(
            (re.search(r"nacherfüll|nacherfuell", lower_text) is not None)
            and (re.search(r"(erst\s+nach\s+zahlung|zahlung\s+voraus)", lower_text) is not None)
        )
        contract_type = "Werkvertrag" if re.search(r"werkvertrag|abnahme|werkleistung", lower_text) else "Kaufvertrag"
        output["309_nr_8b" if contract_type == "Werkvertrag" else "309_nr_8a"] = {
            "contract_type": contract_type,
            "is_b2c": True,
            "is_used_goods": is_used,
            "excludes_defect_claims": excludes_defect,
            "limits_to_third_party_warranty": limits_third_party,
            "limitation_period_months": months,
            "nacherfuellung_conditioned_on_payment": payment_conditioned_nacherfuellung,
            "minderung_excluded": excludes_minderung,
            "ruecktritt_excluded": excludes_ruecktritt,
        }
        confidence = 0.80 if (months is not None or excludes_defect) else 0.72
        return output, confidence

    if category == "LIABILITY / DAMAGES":
        excludes_liability = bool(
            re.search(r"keine\s+haftung|haftung.{0,30}(ausgeschlossen|beschränkt|beschraenkt|begrenzt)", lower_text)
        )
        limits_liability = bool(re.search(r"haftung.{0,20}(beschränkt|beschraenkt|begrenzt|limitiert)", lower_text))
        excludes_personal_injury = bool(
            re.search(
                r"(leben|körper|koerper|gesundheit).{0,35}(ausgeschlossen|beschränkt|beschraenkt|begrenzt)|"
                r"(ausgeschlossen|beschränkt|beschraenkt|begrenzt).{0,35}(leben|körper|koerper|gesundheit)",
                lower_text,
            )
        )
        excludes_gross_negligence = bool(
            (re.search(r"grob(e|er)?\s+fahrläss|grob(e|er)?\s+fahrlass", lower_text) is not None)
            and (re.search(r"ausgeschlossen|beschränkt|beschraenkt|begrenzt", lower_text) is not None)
        )
        excludes_intent = bool((re.search(r"vorsatz", lower_text) is not None) and (re.search(r"ausgeschlossen|beschränkt|beschraenkt|begrenzt", lower_text) is not None))
        output["309_nr_7"] = {
            "excludes_liability": excludes_liability,
            "limits_liability": limits_liability,
            "excludes_personal_injury": excludes_personal_injury,
            "excludes_gross_negligence": excludes_gross_negligence,
            "excludes_intent": excludes_intent,
        }
        confidence = 0.82 if (excludes_personal_injury or excludes_gross_negligence or excludes_intent) else 0.74
        return output, confidence

    if category == "PRICING / PRICE MODIFICATION":
        has_price_increase = bool(re.search(r"preiserhöh|preiserhoeh|preisänder|preisaender|preis[an ]*anpass", lower_text))
        months = parse_duration_months(text)
        if months is None and has_price_increase:
            week_match = re.search(r"innerhalb\s+(\d+)\s+wochen", lower_text)
            if week_match:
                months = float(week_match.group(1)) / 4.0
        output["309_nr_1"] = {
            "has_price_increase": has_price_increase,
            "increase_window_months": months,
        }
        confidence = 0.81 if has_price_increase else 0.70
        return output, confidence

    if category == "PAYMENT DEFAULT / PENALTIES":
        has_penalty = bool(re.search(r"vertragsstrafe|strafe", lower_text))
        late_payment = bool(re.search(r"zahlungsverzug|verspätete\s+zahlung|verspaetete\s+zahlung", lower_text))
        non_acceptance = bool(re.search(r"nichtannahme|nicht\s+annehmen|abnahmeverweiger", lower_text))
        has_lump_sum = bool(re.search(r"pauschal.{0,20}schaden|schadensersatzpauschale", lower_text))
        lump_sum_percentage = parse_percentage(text)
        excludes_lower_damage_proof = bool(
            re.search(r"nachweis.{0,30}(kein|geringer).{0,20}schaden.{0,20}(ausgeschlossen|nicht\s+zulässig|nicht\s+zulaessig|unzulässig|unzulaessig)", lower_text)
        )
        excludes_setoff = bool(re.search(r"aufrechnung.{0,25}(ausgeschlossen|nicht\s+zulässig|nicht\s+zulaessig|unzulässig|unzulaessig)", lower_text))
        only_disputed = bool(re.search(r"nur\s+mit\s+unbestritten|rechtskräftig\s+festgestellt|rechtskraeftig\s+festgestellt|unbestrittenen\s+oder\s+rechtskräftig", lower_text))
        dispenses_mahnung = bool(re.search(r"ohne\s+mahnung", lower_text))
        dispenses_fristsetzung = bool(re.search(r"ohne\s+fristsetzung", lower_text))

        if has_penalty:
            output["309_nr_6"] = {
                "has_penalty": True,
                "applies_to_non_acceptance": non_acceptance,
                "applies_to_late_payment": late_payment,
            }
        if has_lump_sum:
            output["309_nr_5"] = {
                "has_lump_sum": True,
                "lump_sum_percentage": lump_sum_percentage,
                "lump_sum_amount": None,
                "excludes_proof_of_lower_damage": excludes_lower_damage_proof,
            }
        if excludes_setoff or ("aufrechnung" in lower_text):
            output["309_nr_3"] = {
                "excludes_set_off": excludes_setoff or ("aufrechnung" in lower_text),
                "only_excludes_disputed": only_disputed,
            }
        if dispenses_mahnung or dispenses_fristsetzung:
            output["309_nr_4"] = {
                "dispenses_with_mahnung": dispenses_mahnung,
                "dispenses_with_fristsetzung": dispenses_fristsetzung,
            }

        if len(output) == 1:
            output["scope_classification"] = {
                "scope": "AMBIGUOUS",
                "confidence": 0.68,
                "reasoning": "Payment topic detected but no concrete § 309 trigger pattern extracted.",
                "statutory_pointers": ["§ 309 BGB", "§ 307 BGB"],
            }
            return output, 0.66
        return output, 0.79

    return None, None


def extract_primary_result(result_obj: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """Pick first available check result in precedence order for record fields."""
    for bucket in ("violations", "indicative_violations", "needs_review", "valid_checks"):
        values = result_obj.get(bucket) or []
        if values:
            return values[0], bucket
    return None, None


def main() -> None:
    """Run full benchmark and persist JSONL plus aggregate summary."""
    ds = load_dataset("d4br4/agb-de")
    all_rows: list[dict[str, Any]] = []

    for split in ("train", "test"):
        for row in ds[split]:
            enriched = dict(row)
            enriched["_split"] = split
            all_rows.append(enriched)

    records: list[dict[str, Any]] = []
    status_counts: dict[str, int] = {}
    mcp_called_count = 0

    for clause_idx, row in enumerate(all_rows, start=1):
        clause_text = clean_text(row.get("text", ""))
        category, reason = preroute(row)

        record: dict[str, Any] = {
            "clause_id": str(clause_idx),
            "clause_text_truncated": truncate_150(clause_text),
            "prerouting_category": category,
            "prerouting_reasoning": reason,
            "mcp_called": False,
            "silent_law_status": "NOT_CHECKED",
            "prohibition_cited": None,
            "substitution": None,
            "extraction_confidence": None,
            "verdict_confidence": None,
            "checks_performed": None,
            "notes": "",
        }

        if category in RISK_CATEGORIES:
            extracted_data, extraction_confidence = build_extracted_data(category, clause_text)
            if extracted_data is None:
                record["silent_law_status"] = "NEEDS_REVIEW"
                record["notes"] = "Pre-routing mapped to risk category, but extraction payload could not be created."
            else:
                try:
                    checker_output = check_clause(
                        clause_text=clause_text,
                        extracted_data_json=json.dumps(extracted_data, ensure_ascii=False),
                    )
                    checker_result = json.loads(checker_output)
                    record["mcp_called"] = True
                    mcp_called_count += 1
                    record["silent_law_status"] = checker_result.get("overall_status", "NEEDS_REVIEW")
                    record["extraction_confidence"] = round(float(extraction_confidence), 3) if extraction_confidence is not None else None

                    primary, bucket = extract_primary_result(checker_result)
                    if primary is not None:
                        record["prohibition_cited"] = primary.get("paragraph")
                        if bucket == "violations":
                            substitution_data = primary.get("substitution") or {}
                            record["substitution"] = substitution_data.get("statute")
                        record["verdict_confidence"] = primary.get("confidence")
                        record["checks_performed"] = primary.get("checks_performed")

                    if record["silent_law_status"] == "VALID" and not record["checks_performed"]:
                        valid_checks = checker_result.get("valid_checks") or []
                        if valid_checks:
                            record["checks_performed"] = valid_checks[0].get("checks_performed")

                    notes: list[str] = []
                    if checker_result.get("needs_review"):
                        notes.append("Contains NEEDS_REVIEW elements alongside deterministic checks.")
                    if "error" in checker_result:
                        notes.append("Checker returned error payload.")
                    notes.append(
                        f"source_split={row.get('_split')}; dataset_id={row.get('id')}; topic={','.join(row.get('topics') or [])}"
                    )
                    record["notes"] = " ".join(notes)
                except Exception as exc:  # noqa: BLE001
                    record["mcp_called"] = False
                    record["silent_law_status"] = "NEEDS_REVIEW"
                    record["notes"] = f"Checker invocation failed: {exc}"
        else:
            if category.startswith("HARMLESS"):
                record["silent_law_status"] = "NOT_CHECKED"
                record["notes"] = f"Operational/safety clause skipped. source_split={row.get('_split')}; dataset_id={row.get('id')}"
            else:
                record["silent_law_status"] = "NEEDS_REVIEW"
                record["notes"] = (
                    f"Outside direct § 309 benchmark routing. "
                    f"source_split={row.get('_split')}; dataset_id={row.get('id')}"
                )

        status = str(record["silent_law_status"])
        status_counts[status] = status_counts.get(status, 0) + 1
        records.append(record)

    os.makedirs("benchmarks", exist_ok=True)
    output_jsonl = os.path.join("benchmarks", "agb_de_full_silent_law_benchmark.jsonl")
    output_summary = os.path.join("benchmarks", "agb_de_full_silent_law_summary.json")

    with open(output_jsonl, "w", encoding="utf-8") as file_obj:
        for record in records:
            file_obj.write(json.dumps(record, ensure_ascii=False) + "\n")

    summary = {
        "total_clauses": len(records),
        "mcp_called_count": mcp_called_count,
        "status_counts": status_counts,
        "output_file": output_jsonl,
    }

    with open(output_summary, "w", encoding="utf-8") as file_obj:
        json.dump(summary, file_obj, ensure_ascii=False, indent=2)

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
