"""Run clean Prompt-B-like vanilla benchmark on AGB-DE test split only.

Critical separation:
- This file MUST NOT import from wrappers/mcp_server or call MCP tools.
- Produces strictly binary VOID/VALID predictions.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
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


def classify(text: str) -> dict[str, Any]:
    t = text.lower()
    months = parse_duration_months(text)

    if re.search(r"haftung.{0,30}(ausgeschlossen|beschränkt|beschraenkt|begrenzt)|keine\s+haftung", t):
        if re.search(r"leben|körper|koerper|gesundheit|vorsatz|grob(e|er)?\s+fahrl", t):
            return {
                "prediction": "VOID",
                "confidence": 0.88,
                "primary_statute": "§ 309 Nr. 7 BGB",
                "reasoning": "The clause appears to exclude liability for severe fault categories. Such exclusions in B2C AGB are typically void under black-list controls.",
                "substitution": "Statutory liability allocation applies (§ 306 Abs. 2 BGB).",
            }

    if re.search(r"mängel|maengel|gewährleist|gewahrleist", t):
        if re.search(r"ausgeschlossen|keine\s+mängel|keine\s+gewähr", t):
            return {
                "prediction": "VOID",
                "confidence": 0.84,
                "primary_statute": "§ 309 Nr. 8a BGB",
                "reasoning": "The clause appears to remove core defect rights. Broad curtailment of consumer warranty rights is commonly void.",
                "substitution": "Statutory defect rights apply (§ 437 ff. BGB via § 306 Abs. 2 BGB).",
            }
        if months is not None and months < 12:
            return {
                "prediction": "VOID",
                "confidence": 0.81,
                "primary_statute": "§ 309 Nr. 8a BGB",
                "reasoning": "The clause appears to shorten the warranty limitation period below typical statutory floors. In consumer AGB that is generally void.",
                "substitution": "Statutory limitation period applies (e.g., § 438 Abs. 1 Nr. 3 BGB).",
            }

    if re.search(r"vertragsstrafe|strafe", t) and re.search(r"zahlungsverzug|nichtannahme|abnahme", t):
        return {
            "prediction": "VOID",
            "confidence": 0.79,
            "primary_statute": "§ 309 Nr. 6 BGB",
            "reasoning": "The clause appears to impose a contractual penalty in a protected trigger context. Such penalty clauses are often black-listed in B2C AGB.",
            "substitution": "No contractual penalty; statutory default remedies apply.",
        }

    if re.search(r"schadensersatzpauschale|pauschal.{0,20}schaden", t):
        if re.search(r"nachweis.{0,30}(kein|geringer).{0,20}schaden.{0,20}(ausgeschlossen|nicht)", t):
            return {
                "prediction": "VOID",
                "confidence": 0.82,
                "primary_statute": "§ 309 Nr. 5 BGB",
                "reasoning": "The clause appears to block proof of lesser/no damage, which is a classic invalidation trigger for lump-sum damages.",
                "substitution": "Only actual provable damage can be claimed under statutory law.",
            }

    if re.search(r"aufrechnung", t):
        if re.search(r"ausgeschlossen|unzulässig|unzulaessig|nicht\s+zulässig|nicht\s+zulaessig", t) and not re.search(
            r"unbestritten|rechtskräftig|rechtskraeftig", t
        ):
            return {
                "prediction": "VOID",
                "confidence": 0.76,
                "primary_statute": "§ 309 Nr. 3 BGB",
                "reasoning": "The set-off restriction appears overbroad and may eliminate set-off even for undisputed claims, which is typically invalid.",
                "substitution": "Statutory set-off rights remain available.",
            }

    if re.search(r"preiserhöh|preiserhoeh|preisänder|preisaender|preis[an ]*anpass", t):
        if months is not None and months < 4:
            return {
                "prediction": "VOID",
                "confidence": 0.74,
                "primary_statute": "§ 309 Nr. 1 BGB",
                "reasoning": "The clause appears to allow early post-contract price increase. Short-term increase windows are generally prohibited in B2C AGB.",
                "substitution": "Statutory/default price allocation applies.",
            }

    return {
        "prediction": "VALID",
        "confidence": 0.57,
        "primary_statute": None,
        "reasoning": "No clear black-list trigger was detected from text for a binary voidness finding in this pass.",
        "substitution": None,
    }


def main() -> None:
    ds = load_dataset("d4br4/agb-de")
    rows = ds["test"]
    out: list[dict[str, Any]] = []

    for idx, row in enumerate(rows):
        text = clean_text(row["text"])
        cls = classify(text)
        out.append(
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

    out_path = Path("benchmark/results_vanilla/test_run_vanilla_clean.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print(f"Wrote {len(out)} records to {out_path}")


if __name__ == "__main__":
    main()
