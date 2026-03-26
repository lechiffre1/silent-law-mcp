"""Generate vanilla control predictions (no MCP tools) for AGB-DE.

This script creates a full-dataset binary prediction file in the expected
Prompt-B-like structure:
  - prediction: VOID | VALID
  - confidence
  - primary_statute
  - reasoning
  - substitution
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from datasets import load_dataset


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


def classify_clause(text: str) -> dict[str, Any]:
    """Return binary vanilla prediction with statute guess."""
    t = text.lower()
    months = parse_duration_months(text)

    # § 309 Nr. 7 - liability exclusions
    if re.search(r"haftung.{0,30}(ausgeschlossen|beschränkt|beschraenkt|begrenzt)|keine\s+haftung", t):
        if re.search(r"leben|körper|koerper|gesundheit|vorsatz|grob(e|er)?\s+fahrl", t):
            return {
                "prediction": "VOID",
                "confidence": 0.9,
                "primary_statute": "§ 309 Nr. 7 BGB",
                "reasoning": "The clause appears to exclude or limit liability for severe fault categories. In B2C AGB, exclusions touching life/body/health, intent, or gross negligence are typically void.",
                "substitution": "Statutory liability regime applies under § 306 Abs. 2 BGB.",
            }

    # § 309 Nr. 8a/8b - warranty period and defect rights
    if re.search(r"mängel|maengel|gewährleist|gewahrleist", t):
        if re.search(r"ausgeschlossen|keine\s+mängel|keine\s+gewähr", t):
            return {
                "prediction": "VOID",
                "confidence": 0.86,
                "primary_statute": "§ 309 Nr. 8a BGB",
                "reasoning": "The clause appears to remove or severely curtail defect rights. Such broad warranty exclusions in consumer AGB are commonly prohibited.",
                "substitution": "Statutory defect-rights framework applies (§ 437 ff. BGB via § 306 Abs. 2 BGB).",
            }
        if months is not None and months < 12:
            return {
                "prediction": "VOID",
                "confidence": 0.82,
                "primary_statute": "§ 309 Nr. 8a BGB",
                "reasoning": "The warranty limitation period appears materially shortened. Consumer warranty periods below statutory minimums are typically void.",
                "substitution": "Statutory limitation period applies (e.g., § 438 Abs. 1 Nr. 3 BGB).",
            }

    # § 309 Nr. 6 - contractual penalty in non-acceptance/late payment context
    if re.search(r"vertragsstrafe|strafe", t) and re.search(r"zahlungsverzug|nichtannahme|abnahme", t):
        return {
            "prediction": "VOID",
            "confidence": 0.8,
            "primary_statute": "§ 309 Nr. 6 BGB",
            "reasoning": "The clause appears to impose a contractual penalty tied to protected trigger situations. Such penalty constructions in consumer AGB are often prohibited.",
            "substitution": "No contractual penalty; statutory default remedies apply under § 306 Abs. 2 BGB.",
        }

    # § 309 Nr. 5 - lump-sum damages with restricted counter-proof
    if re.search(r"schadensersatzpauschale|pauschal.{0,20}schaden", t):
        if re.search(r"nachweis.{0,30}(kein|geringer).{0,20}schaden.{0,20}(ausgeschlossen|nicht)", t):
            return {
                "prediction": "VOID",
                "confidence": 0.84,
                "primary_statute": "§ 309 Nr. 5 BGB",
                "reasoning": "The clause seems to block proof of lower or no damage. This is a core prohibition for lump-sum damage clauses in consumer AGB.",
                "substitution": "Actual proven damages regime applies under statutory law (§ 306 Abs. 2 BGB).",
            }

    # § 309 Nr. 3 - overbroad set-off exclusion
    if re.search(r"aufrechnung", t) and re.search(r"ausgeschlossen|unzulässig|unzulaessig|nicht\s+zulässig|nicht\s+zulaessig", t):
        if not re.search(r"unbestritten|rechtskräftig|rechtskraeftig", t):
            return {
                "prediction": "VOID",
                "confidence": 0.78,
                "primary_statute": "§ 309 Nr. 3 BGB",
                "reasoning": "The clause likely excludes set-off too broadly. Consumer AGB must preserve set-off at least for undisputed or legally established claims.",
                "substitution": "Statutory set-off rights remain available under default law.",
            }

    # § 309 Nr. 13 - stricter-than-text form requirements
    if re.search(r"einschreiben|notariell|schriftform", t) and re.search(r"nur|ausschließlich|ausschliesslich", t):
        return {
            "prediction": "VOID",
            "confidence": 0.74,
            "primary_statute": "§ 309 Nr. 13 BGB",
            "reasoning": "The clause appears to require an unduly strict form for consumer declarations. Overly strict notice-form requirements in AGB are often void.",
            "substitution": "Statutory/formally permissible declaration rules apply under § 306 Abs. 2 BGB.",
        }

    # § 309 Nr. 14 - deemed receipt fictions
    if re.search(r"gilt als zugegangen|zugangsfiktion|fingiert", t):
        return {
            "prediction": "VOID",
            "confidence": 0.72,
            "primary_statute": "§ 309 Nr. 14 BGB",
            "reasoning": "The clause appears to use a deemed-receipt fiction. Such fictive receipt mechanisms are frequently prohibited in consumer AGB.",
            "substitution": "Actual statutory receipt principles apply under default law.",
        }

    # pricing-related short-term increase signal
    if re.search(r"preiserhöh|preiserhoeh|preisänder|preisaender|preis[an ]*anpass", t):
        if months is not None and months < 4:
            return {
                "prediction": "VOID",
                "confidence": 0.75,
                "primary_statute": "§ 309 Nr. 1 BGB",
                "reasoning": "The clause appears to permit a short-term price increase soon after contract conclusion. Such early price increase clauses are generally prohibited in consumer AGB.",
                "substitution": "Statutory/default price regime applies via § 306 Abs. 2 BGB.",
            }

    return {
        "prediction": "VALID",
        "confidence": 0.58,
        "primary_statute": None,
        "reasoning": "No clear blacklist-pattern signal was detected for an automatic voidness classification. The clause appears facially compatible with consumer AGB control on this limited binary pass.",
        "substitution": None,
    }


def main() -> None:
    ds = load_dataset("d4br4/agb-de")
    rows: list[dict[str, Any]] = []

    for split in ("train", "test"):
        for item in ds[split]:
            row = dict(item)
            row["_split"] = split
            rows.append(row)

    results: list[dict[str, Any]] = []
    for idx, row in enumerate(rows, start=1):
        text = clean_text(row.get("text", ""))
        cls = classify_clause(text)
        results.append(
            {
                "clause_id": str(idx),
                "clause_text_truncated": truncate_150(text),
                "prediction": cls["prediction"],
                "confidence": cls["confidence"],
                "primary_statute": cls["primary_statute"],
                "reasoning": cls["reasoning"],
                "substitution": cls["substitution"],
            }
        )

    os.makedirs("benchmark/results_vanilla", exist_ok=True)
    out_path = "benchmark/results_vanilla/full_run_vanilla.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"Wrote {len(results)} vanilla predictions to {out_path}")


if __name__ == "__main__":
    main()
