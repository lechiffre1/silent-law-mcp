"""Run clean Prompt-A-like MCP benchmark on AGB-DE test split only.

Notes:
- Uses only clause text for pre-routing/extraction (no dataset topic leakage).
- Calls Silent Law checker path for in-scope § 309 risk categories.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
import sys

from datasets import load_dataset

# Ensure project root is importable when script runs from benchmark/ path.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from wrappers.mcp_server import check_clause


RISK_CATEGORIES = {
    "WARRANTY / DEFECT RIGHTS",
    "LIABILITY / DAMAGES",
    "PAYMENT DEFAULT / PENALTIES",
    "PRICING / PRICE MODIFICATION",
}


def clean_text(text: str | None) -> str:
    return (text or "").replace("\r", " ").replace("\n", " ").strip()


def truncate_150(text: str) -> str:
    return clean_text(text)[:150]


def parse_duration_months(text: str) -> float | None:
    values: list[float] = []
    for match in re.finditer(r"(\d+[\.,]?\d*)\s*(monat(?:e|en)?|jahr(?:e|en)?)", text, flags=re.I):
        value = float(match.group(1).replace(",", "."))
        if match.group(2).lower().startswith("jahr"):
            value *= 12.0
        values.append(value)
    return min(values) if values else None


def parse_percentage(text: str) -> float | None:
    m = re.search(r"(\d+[\.,]?\d*)\s*%", text)
    return float(m.group(1).replace(",", ".")) if m else None


def preroute_from_text(text: str) -> tuple[str, str]:
    """Text-only functional routing."""
    t = text.lower()

    if re.search(r"mängel|maengel|gewährleist|gewahrleist|nacherfüll|nacherfuell", t):
        return (
            "WARRANTY / DEFECT RIGHTS",
            "The clause functionally reallocates defect-right remedies, limitation periods, or conditions for cure.",
        )
    if re.search(r"haftung|schadensersatz", t):
        return (
            "LIABILITY / DAMAGES",
            "The clause allocates risk by limiting, excluding, or expanding liability and damages exposure.",
        )
    if re.search(r"preis|entgelt|gebühr|gebuehr|preiserhöh|preiserhoeh|preisänder|preisaender", t):
        return (
            "PRICING / PRICE MODIFICATION",
            "The clause changes consumer payment burden through pricing structure or future price adjustment.",
        )
    if re.search(r"zahlung|zahlungsverzug|mahnung|fristsetzung|aufrechnung|vertragsstrafe|pauschal", t):
        return (
            "PAYMENT DEFAULT / PENALTIES",
            "The clause shifts default/payment risk by imposing penalties, collection mechanics, or payment constraints.",
        )
    if re.search(r"liefer|versand|zustellung|erfüllung|erfuellung", t):
        return (
            "DELIVERY / PERFORMANCE",
            "The clause primarily structures delivery and operational performance rather than core § 309 black-list risk.",
        )
    if re.search(r"widerruf|kündig|kuendig|laufzeit|verlänger|verlaenger", t):
        return (
            "CONTRACT DURATION / TERMINATION",
            "The clause functionally affects entry/exit timing and termination rights rather than direct § 309 black-list terms.",
        )
    if re.search(r"datenschutz|cookies|sprache|textform|beschreibung|sicherheit|entsorgung", t):
        return (
            "HARMLESS / OPERATIONAL / SAFETY",
            "The clause appears informational or operational and does not directly reallocate statutory black-list risk.",
        )
    return (
        "OTHER (formal/applicability/jurisdiction)",
        "The clause is mainly formal or structural and does not clearly map to core § 309 risk categories.",
    )


def build_extracted_data(category: str, text: str) -> tuple[dict[str, Any] | None, float | None]:
    t = text.lower()
    out: dict[str, Any] = {
        "scope_classification": {
            "scope": "IN_SCOPE_309",
            "confidence": 0.80,
            "reasoning": "Text-only routing indicates § 309-adjacent risk family.",
            "statutory_pointers": ["§ 309 BGB"],
        }
    }

    if category == "WARRANTY / DEFECT RIGHTS":
        months = parse_duration_months(text)
        is_used = bool(re.search(r"gebraucht|second\s*hand|used\s+goods", t))
        contract_type = "Werkvertrag" if re.search(r"werkvertrag|abnahme|werkleistung", t) else "Kaufvertrag"
        out["309_nr_8b" if contract_type == "Werkvertrag" else "309_nr_8a"] = {
            "contract_type": contract_type,
            "is_b2c": True,
            "is_used_goods": is_used,
            "excludes_defect_claims": bool(re.search(r"(mängel|maengel|gewähr|gewahr).{0,25}(ausgeschlossen|entfällt|entfaellt|nicht)", t)),
            "limits_to_third_party_warranty": bool(re.search(r"(nur|ausschließ|ausschliess).{0,30}(hersteller|dritt)", t)),
            "limitation_period_months": months,
            "nacherfuellung_conditioned_on_payment": bool(re.search(r"nacherfüll|nacherfuell", t) and re.search(r"zahlung", t)),
            "minderung_excluded": bool(re.search(r"minderung.{0,20}(ausgeschlossen|entfällt|entfaellt|nicht)", t)),
            "ruecktritt_excluded": bool(re.search(r"(rücktritt|ruecktritt).{0,20}(ausgeschlossen|entfällt|entfaellt|nicht)", t)),
        }
        return out, (0.82 if months is not None else 0.74)

    if category == "LIABILITY / DAMAGES":
        out["309_nr_7"] = {
            "excludes_liability": bool(re.search(r"keine\s+haftung|haftung.{0,30}(ausgeschlossen|beschränkt|beschraenkt|begrenzt)", t)),
            "limits_liability": bool(re.search(r"haftung.{0,20}(beschränkt|beschraenkt|begrenzt|limitiert)", t)),
            "excludes_personal_injury": bool(re.search(r"leben|körper|koerper|gesundheit", t) and re.search(r"ausgeschlossen|beschränkt|beschraenkt|begrenzt", t)),
            "excludes_gross_negligence": bool(re.search(r"grob(e|er)?\s+fahrl", t) and re.search(r"ausgeschlossen|beschränkt|beschraenkt|begrenzt", t)),
            "excludes_intent": bool(re.search(r"vorsatz", t) and re.search(r"ausgeschlossen|beschränkt|beschraenkt|begrenzt", t)),
        }
        return out, 0.78

    if category == "PRICING / PRICE MODIFICATION":
        out["309_nr_1"] = {
            "has_price_increase": bool(re.search(r"preiserhöh|preiserhoeh|preisänder|preisaender|preis[an ]*anpass", t)),
            "increase_window_months": parse_duration_months(text),
        }
        return out, 0.76

    if category == "PAYMENT DEFAULT / PENALTIES":
        if re.search(r"vertragsstrafe|strafe", t):
            out["309_nr_6"] = {
                "has_penalty": True,
                "applies_to_non_acceptance": bool(re.search(r"nichtannahme|abnahmeverweiger", t)),
                "applies_to_late_payment": bool(re.search(r"zahlungsverzug|verspätete\s+zahlung|verspaetete\s+zahlung", t)),
            }
        if re.search(r"schadensersatzpauschale|pauschal.{0,20}schaden", t):
            out["309_nr_5"] = {
                "has_lump_sum": True,
                "lump_sum_percentage": parse_percentage(text),
                "lump_sum_amount": None,
                "excludes_proof_of_lower_damage": bool(re.search(r"nachweis.{0,30}(kein|geringer).{0,20}schaden.{0,20}(ausgeschlossen|nicht)", t)),
            }
        if re.search(r"aufrechnung", t):
            out["309_nr_3"] = {
                "excludes_set_off": bool(re.search(r"aufrechnung.{0,25}(ausgeschlossen|unzulässig|unzulaessig|nicht\s+zulässig|nicht\s+zulaessig)", t)),
                "only_excludes_disputed": bool(re.search(r"unbestritten|rechtskräftig|rechtskraeftig", t)),
            }
        if re.search(r"mahnung|fristsetzung", t):
            out["309_nr_4"] = {
                "dispenses_with_mahnung": bool(re.search(r"ohne\s+mahnung", t)),
                "dispenses_with_fristsetzung": bool(re.search(r"ohne\s+fristsetzung", t)),
            }

        if len(out) == 1:
            out["scope_classification"] = {
                "scope": "AMBIGUOUS",
                "confidence": 0.67,
                "reasoning": "Payment/default signal found but no concrete § 309 trigger extracted.",
                "statutory_pointers": ["§ 309 BGB", "§ 307 BGB"],
            }
            return out, 0.67
        return out, 0.77

    return None, None


def extract_primary(result_obj: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    for key in ("violations", "indicative_violations", "needs_review", "valid_checks"):
        arr = result_obj.get(key) or []
        if arr:
            return arr[0], key
    return None, None


def main() -> None:
    ds = load_dataset("d4br4/agb-de")
    rows = ds["test"]
    records: list[dict[str, Any]] = []

    for idx, row in enumerate(rows):
        text = clean_text(row["text"])
        category, reason = preroute_from_text(text)
        rec: dict[str, Any] = {
            "clause_id": str(idx),
            "clause_text_truncated": truncate_150(text),
            "prerouting_category": category,
            "prerouting_reasoning": reason,
            "mcp_called": False,
            "silent_law_status": "NOT_CHECKED",
            "prohibition_cited": None,
            "substitution": None,
            "extraction_confidence": None,
            "verdict_confidence": None,
            "checks_performed": None,
            "notes": "test_split_only",
        }

        if category in RISK_CATEGORIES:
            extracted, econf = build_extracted_data(category, text)
            if extracted is None:
                rec["silent_law_status"] = "NEEDS_REVIEW"
                rec["notes"] = "extraction_failed"
            else:
                raw = check_clause(clause_text=text, extracted_data_json=json.dumps(extracted, ensure_ascii=False))
                parsed = json.loads(raw)
                rec["mcp_called"] = True
                rec["silent_law_status"] = parsed.get("overall_status", "NEEDS_REVIEW")
                rec["extraction_confidence"] = econf
                primary, bucket = extract_primary(parsed)
                if primary:
                    rec["prohibition_cited"] = primary.get("paragraph")
                    rec["verdict_confidence"] = primary.get("confidence")
                    rec["checks_performed"] = primary.get("checks_performed")
                    if bucket == "violations":
                        rec["substitution"] = (primary.get("substitution") or {}).get("statute")
        else:
            if category.startswith("HARMLESS"):
                rec["silent_law_status"] = "NOT_CHECKED"
            else:
                rec["silent_law_status"] = "NEEDS_REVIEW"
                rec["notes"] = "outside_309_scope_routing"

        records.append(rec)

    out_path = Path("benchmark/results_mcp/test_run_mcp_clean.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    print(f"Wrote {len(records)} records to {out_path}")


if __name__ == "__main__":
    main()
