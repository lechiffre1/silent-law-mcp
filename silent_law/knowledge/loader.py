# Copyright 2026 Jasper Michieka
# Licensed under the Apache License, Version 2.0
# See LICENSE file for details

"""
Knowledge base loader for § 309 BGB prohibitions and substitution rules.
Loads JSON files once and provides structured access.
"""

import json
from pathlib import Path
from functools import lru_cache

_KB_DIR = Path(__file__).parent


@lru_cache(maxsize=1)
def load_prohibitions() -> dict:
    with open(_KB_DIR / "prohibitions.json", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def load_substitutions() -> dict:
    with open(_KB_DIR / "substitutions.json", encoding="utf-8") as f:
        return json.load(f)


def get_prohibition(prohibition_id: str) -> dict | None:
    data = load_prohibitions()
    for p in data["prohibitions"]:
        if p["id"] == prohibition_id:
            return p
    return None


def get_substitution(prohibition_id: str) -> dict | None:
    data = load_substitutions()
    for s in data["substitutions"]:
        if s["prohibition_id"] == prohibition_id:
            return s
    return None


def get_all_prohibitions() -> list[dict]:
    return load_prohibitions()["prohibitions"]


def get_prohibition_by_number(number: str | int) -> dict | None:
    """Look up a prohibition by its BGB number (e.g., '8a', 7, '9')."""
    num_str = str(number)
    data = load_prohibitions()
    for p in data["prohibitions"]:
        if str(p["number"]) == num_str:
            return p
    return None


def get_extraction_hints(prohibition_id: str) -> list[str]:
    """Return keyword hints for LLM extraction for a given prohibition."""
    prohibition = get_prohibition(prohibition_id)
    if not prohibition:
        return []
    hints = []
    for sub in prohibition.get("sub_provisions", []):
        hints.extend(sub.get("extraction_hints", []))
    return list(set(hints))
