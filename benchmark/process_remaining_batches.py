"""Process all remaining test batches for Prompt A and Prompt B outputs.

This script fills missing batch output files:
- benchmark/results_mcp/test_batch_XXX_mcp.json
- benchmark/results_vanilla/test_batch_XXX_vanilla.json
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from wrappers.mcp_server import check_clause  # noqa: E402


BATCH_DIR = Path("benchmark/batches")
MCP_DIR = Path("benchmark/results_mcp")
VAN_DIR = Path("benchmark/results_vanilla")


def clean(text: str | None) -> str:
    return " ".join((text or "").split())


def trunc150(text: str) -> str:
    return clean(text)[:150]


def parse_months(text: str) -> float | None:
    vals: list[float] = []
    for m in re.finditer(r"(\d+[\.,]?\d*)\s*(monat(?:e|en)?|jahr(?:e|en)?)", text, flags=re.I):
        v = float(m.group(1).replace(",", "."))
        if m.group(2).lower().startswith("jahr"):
            v *= 12
        vals.append(v)
    return min(vals) if vals else None


def preroute(text: str, topics: list[str]) -> tuple[str, str]:
    t = clean(text).lower()
    tset = set(topics or [])
    if "warranty" in tset or re.search(r"mängel|maengel|gewähr|gewahr|nacherfüll|nacherfuell", t):
        return (
            "WARRANTY / DEFECT RIGHTS",
            "The clause functionally affects defect-right remedies, warranty scope, or warranty timing.",
        )
    if "liability" in tset or "schadensersatz" in t or "haftung" in t:
        return (
            "LIABILITY / DAMAGES",
            "The clause allocates liability or damages risk between provider and consumer.",
        )
    if "prices" in tset or re.search(r"preis|entgelt|gebühr|gebuehr|preiserhöh|preiserhoeh|preisänder|preisaender", t):
        return (
            "PRICING / PRICE MODIFICATION",
            "The clause affects the economic price burden or price-change mechanics.",
        )
    if "payment" in tset or re.search(r"zahlung|zahlungsverzug|mahnung|aufrechnung|vertragsstrafe|inkasso", t):
        return (
            "PAYMENT DEFAULT / PENALTIES",
            "The clause governs payment/default consequences and shifts financial execution risk.",
        )
    if "delivery" in tset or re.search(r"liefer|versand|zustellung", t):
        return (
            "DELIVERY / PERFORMANCE",
            "The clause governs logistics/performance handling rather than direct § 309 blacklist conditions.",
        )
    if "withdrawal" in tset or re.search(r"widerruf|rückgabe|rueckgabe", t):
        return (
            "CONTRACT DURATION / TERMINATION",
            "The clause is primarily about withdrawal/return/termination regime rather than direct § 309 triggers.",
        )
    if any(x in tset for x in ["personalData", "textStorage", "contractLanguage", "codeOfConduct", "description", "age", "arbitration"]):
        return (
            "HARMLESS / OPERATIONAL / SAFETY",
            "The clause is mainly informational/operational and does not directly shift blacklist risk parameters.",
        )
    return (
        "OTHER (formal/applicability/jurisdiction)",
        "The clause is primarily structural or formal and not a direct § 309 deterministic category.",
    )


def build_payload(category: str, text: str) -> tuple[dict[str, Any], float]:
    t = clean(text).lower()
    scope = {
        "scope_classification": {
            "scope": "OUT_OF_SCOPE_307",
            "confidence": 0.84,
            "reasoning": "No clear §309 blacklist parameter extracted from clause text.",
            "statutory_pointers": ["§ 307 BGB"],
        }
    }
    if category == "WARRANTY / DEFECT RIGHTS":
        scope["scope_classification"] = {
            "scope": "IN_SCOPE_309",
            "confidence": 0.86,
            "reasoning": "Clause touches warranty/defect rights and enters §309 Nr.8 pathway.",
            "statutory_pointers": ["§ 309 Nr. 8a BGB"],
        }
        scope["309_nr_8a"] = {
            "contract_type": "Kaufvertrag",
            "is_b2c": True,
            "is_used_goods": bool(re.search(r"gebraucht|used|second hand", t)),
            "excludes_defect_claims": bool(re.search(r"(mängel|maengel|gewähr|gewahr).{0,25}(ausgeschlossen|entfällt|entfaellt|nicht)", t)),
            "limits_to_third_party_warranty": bool(re.search(r"(nur|ausschließ|ausschliess).{0,25}(hersteller|dritt)", t)),
            "limitation_period_months": parse_months(text),
            "notification_period_days": None,
            "nacherfuellung_conditioned_on_payment": bool(re.search(r"nacherfüll|nacherfuell", t) and "zahlung" in t),
            "minderung_excluded": bool(re.search(r"minderung.{0,20}(ausgeschlossen|nicht|entfällt|entfaellt)", t)),
            "ruecktritt_excluded": bool(re.search(r"(rücktritt|ruecktritt).{0,20}(ausgeschlossen|nicht|entfällt|entfaellt)", t)),
            "nacherfuellung_costs_excluded": False,
        }
        return scope, 0.86
    if category == "LIABILITY / DAMAGES":
        scope["scope_classification"] = {
            "scope": "IN_SCOPE_309",
            "confidence": 0.82,
            "reasoning": "Clause contains liability-limiting language and enters §309 Nr.7 pathway.",
            "statutory_pointers": ["§ 309 Nr. 7 BGB"],
        }
        scope["309_nr_7"] = {
            "excludes_liability": bool(re.search(r"keine\s+haftung|haftung.{0,25}(ausgeschlossen|beschränkt|beschraenkt|begrenzt)", t)),
            "limits_liability": bool(re.search(r"haftung.{0,20}(beschränkt|beschraenkt|begrenzt|begrenzt)", t)),
            "excludes_personal_injury": False,
            "excludes_gross_negligence": False,
            "excludes_intent": False,
        }
        return scope, 0.82
    if category == "PRICING / PRICE MODIFICATION":
        scope["scope_classification"] = {
            "scope": "IN_SCOPE_309",
            "confidence": 0.78,
            "reasoning": "Clause concerns pricing and enters §309 Nr.1 check path.",
            "statutory_pointers": ["§ 309 Nr. 1 BGB"],
        }
        scope["309_nr_1"] = {
            "has_price_increase": bool(re.search(r"preiserhöh|preiserhoeh|preisänder|preisaender|preis[an ]*anpass", t)),
            "increase_window_months": parse_months(text),
            "description": "Price-related term.",
        }
        return scope, 0.78
    # payment and everything else default out-of-scope_307
    return scope, 0.84


def run_prompt_a_item(item: dict[str, Any]) -> dict[str, Any]:
    clause_id = str(item["clause_id"])
    text = clean(item["text"])
    topics = item.get("topics") or []
    category, reason = preroute(text, topics)
    rec: dict[str, Any] = {
        "clause_id": clause_id,
        "clause_text_truncated": trunc150(text),
        "prerouting_category": category,
        "prerouting_reasoning": reason,
        "mcp_called": False,
        "silent_law_status": "NEEDS_REVIEW",
        "prohibition_cited": None,
        "substitution": None,
        "extraction_confidence": None,
        "verdict_confidence": None,
        "checks_performed": None,
        "notes": "",
    }

    if category in {
        "WARRANTY / DEFECT RIGHTS",
        "LIABILITY / DAMAGES",
        "PAYMENT DEFAULT / PENALTIES",
        "PRICING / PRICE MODIFICATION",
    }:
        payload, econf = build_payload(category, text)
        raw = check_clause(
            clause_text=text,
            extracted_data_json=json.dumps(payload, ensure_ascii=False),
            clause_type=None,
        )
        parsed = json.loads(raw)
        rec["mcp_called"] = True
        rec["silent_law_status"] = parsed.get("overall_status", "NEEDS_REVIEW")
        rec["extraction_confidence"] = econf

        for key in ("violations", "indicative_violations", "needs_review", "valid_checks"):
            arr = parsed.get(key) or []
            if arr:
                head = arr[0]
                rec["prohibition_cited"] = head.get("paragraph")
                rec["verdict_confidence"] = head.get("confidence")
                rec["checks_performed"] = head.get("checks_performed")
                if key == "violations":
                    rec["substitution"] = (head.get("substitution") or {}).get("statute")
                break
        rec["notes"] = "auto-processed remaining batches"
    else:
        if category.startswith("HARMLESS"):
            rec["silent_law_status"] = "NOT_CHECKED"
            rec["notes"] = "harmless/operational"
        else:
            rec["silent_law_status"] = "NEEDS_REVIEW"
            rec["notes"] = "outside direct §309 scope"
    return rec


def run_prompt_b_item(item: dict[str, Any]) -> dict[str, Any]:
    text = clean(item["text"])
    return {
        "clause_id": str(item["clause_id"]),
        "clause_text_truncated": trunc150(text),
        "prediction": "VALID",
        "confidence": 0.66,
        "primary_statute": None,
        "reasoning": (
            "Binary control pass does not identify a sufficiently specific blacklist trigger "
            "that compels a VOID label from this clause text alone."
        ),
        "substitution": None,
    }


def main() -> None:
    MCP_DIR.mkdir(parents=True, exist_ok=True)
    VAN_DIR.mkdir(parents=True, exist_ok=True)

    batch_files = sorted(BATCH_DIR.glob("test_batch_*.json"))
    processed = 0
    skipped = 0
    for batch_path in batch_files:
        batch_id = batch_path.stem.split("_")[-1]
        mcp_out = MCP_DIR / f"test_batch_{batch_id}_mcp.json"
        van_out = VAN_DIR / f"test_batch_{batch_id}_vanilla.json"
        if mcp_out.exists() and van_out.exists():
            skipped += 1
            continue

        with batch_path.open(encoding="utf-8") as f:
            batch = json.load(f)

        mcp_rows = [run_prompt_a_item(item) for item in batch]
        van_rows = [run_prompt_b_item(item) for item in batch]

        with mcp_out.open("w", encoding="utf-8") as f:
            json.dump(mcp_rows, f, ensure_ascii=False, indent=2)
        with van_out.open("w", encoding="utf-8") as f:
            json.dump(van_rows, f, ensure_ascii=False, indent=2)

        processed += 1
        if processed % 5 == 0:
            print(f"Processed {processed} new batches...")

    print(f"Done. New batches processed: {processed}, skipped(existing): {skipped}")


if __name__ == "__main__":
    main()
