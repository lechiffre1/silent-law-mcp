# Copyright 2026 Jasper Michieka
# Licensed under the Apache License, Version 2.0
# See LICENSE file for details

"""
Silent Law: § 309 BGB Statutory Compliance Checker

Model-agnostic Python core for checking German AGB clauses against
all 16 mandatory prohibitions in § 309 BGB. Determines voidness
(Nichtigkeit) and maps statutory substitution rules.

Architecture:
  Inner ring — this package never imports transport layers (FastMCP, FastAPI, etc.).
  Validation functions take Pydantic models in and return Pydantic models out.
"""

__version__ = "0.1.0"
