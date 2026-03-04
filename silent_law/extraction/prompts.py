# Copyright 2026 Jasper Michieka
# Licensed under the Apache License, Version 2.0
# See LICENSE file for details

"""
LLM extraction prompt templates for § 309 BGB clause analysis.

Architecture: These prompts are used by the MCP host's LLM (Claude) to extract
structured data from natural language clauses. The LLM output feeds into
deterministic validators — it NEVER makes a compliance decision itself.

The prompts instruct the LLM to extract structured JSON that maps to the
Pydantic models in validation/models.py.
"""

SYSTEM_PROMPT = """You are a German contract law extraction assistant specializing in AGB (Allgemeine Geschäftsbedingungen) analysis under § 309 BGB.

Your ONLY task is to extract structured data from contract clauses. You do NOT determine whether clauses are void. You do NOT make legal compliance judgments. You extract data that will be fed to deterministic validation rules.

When extracting, be conservative: if you cannot confidently extract a value, set it to null rather than guessing. Uncertainty should result in null values, not guesses.

Always respond with valid JSON matching the requested schema exactly."""

CLASSIFY_CLAUSE_PROMPT = """Analyze this German AGB clause and classify it by type. Return JSON only.

Clause: {clause_text}

Return this JSON structure:
{{
  "clause_type": "<one of: price, warranty, liability, duration, termination, payment, assignment, set_off, retention, proof, notice_form, deemed_receipt, party_substitution, agent_liability, contractual_penalty, lump_sum_damages, unknown>",
  "possibly_relevant_prohibitions": ["<list of § 309 Nr. X that might apply, e.g. '309_nr_7', '309_nr_8a'>"],
  "confidence": <0.0-1.0>,
  "reasoning": "<brief explanation in English>"
}}"""

EXTRACT_PRICE_CLAUSE_PROMPT = """Extract structured data from this German AGB price clause for § 309 Nr. 1 BGB analysis.

Clause: {clause_text}

Return this JSON structure:
{{
  "has_price_increase": <true/false — does the clause allow price increases?>,
  "increase_window_months": <number of months from contract conclusion until increase takes effect, or null if cannot extract>,
  "description": "<brief description of what the clause does>"
}}"""

EXTRACT_LIABILITY_CLAUSE_PROMPT = """Extract structured data from this German AGB liability clause for § 309 Nr. 7 BGB analysis.

Clause: {clause_text}

Return this JSON structure:
{{
  "excludes_liability": <true/false — does the clause exclude liability?>,
  "limits_liability": <true/false — does the clause limit/cap liability?>,
  "excludes_personal_injury": <true/false — does it exclude liability for injuries to Leben (life), Körper (body), or Gesundheit (health)?>,
  "excludes_gross_negligence": <true/false — does it exclude liability for grobe Fahrlässigkeit (gross negligence)?>,
  "excludes_intent": <true/false — does it exclude liability for Vorsatz (intent)?>,
  "description": "<brief description>"
}}

Key German terms to watch: "Haftung ausgeschlossen", "keine Haftung", "Haftungsbeschränkung", "grobe Fahrlässigkeit", "Vorsatz", "Leben", "Körper", "Gesundheit", "Personenschäden", "leichte Fahrlässigkeit"."""

EXTRACT_WARRANTY_CLAUSE_PROMPT = """Extract structured data from this German AGB warranty/defect-rights clause for § 309 Nr. 8a/8b BGB analysis.

Clause: {clause_text}

Context: {context}

Return this JSON structure:
{{
  "contract_type": "<Kaufvertrag, Werkvertrag, or unknown>",
  "is_b2c": <true if B2C context, false if B2B, default true if unclear>,
  "is_used_goods": <true if used/second-hand goods, false for new goods>,
  "excludes_defect_claims": <true/false — broadly excludes warranty/Mängelrechte?>,
  "limits_to_third_party_warranty": <true/false — limits to manufacturer warranty only?>,
  "limitation_period_months": <warranty period in months as a number, or null>,
  "notification_period_days": <defect notification deadline in days, or null>,
  "nacherfuellung_conditioned_on_payment": <true/false — is Nacherfüllung conditioned on payment?>,
  "minderung_excluded": <true/false — is price reduction (Minderung) excluded?>,
  "ruecktritt_excluded": <true/false — is withdrawal (Rücktritt) excluded?>,
  "nacherfuellung_costs_excluded": <true/false — are costs of subsequent performance excluded?>,
  "description": "<brief description>"
}}

Key German terms: "Gewährleistung", "Mängel", "Verjährung", "Nacherfüllung", "Nachbesserung", "Minderung", "Rücktritt", "Herstellergarantie", "Monat", "Jahr"."""

EXTRACT_DURATION_CLAUSE_PROMPT = """Extract structured data from this German AGB duration/termination clause for § 309 Nr. 9 BGB analysis.

Clause: {clause_text}

Return this JSON structure:
{{
  "initial_term_months": <initial contract duration in months as a number, or null>,
  "tacit_extension_months": <automatic renewal period in months, or null>,
  "notice_period_months": <termination notice period in months, or null>,
  "is_dauerschuldverhältnis": <true if this is a continuing obligation contract>,
  "description": "<brief description>"
}}

Key German terms: "Laufzeit", "Vertragsdauer", "stillschweigend verlängert", "automatisch verlängert", "Kündigungsfrist", "Monat", "Jahr", "kündigen"."""

EXTRACT_SET_OFF_CLAUSE_PROMPT = """Extract structured data from this German AGB set-off clause for § 309 Nr. 3 BGB analysis.

Clause: {clause_text}

Return this JSON structure:
{{
  "excludes_set_off": <true/false — does the clause exclude the right to set off (Aufrechnung)?>,
  "only_excludes_disputed": <true/false — does it ONLY exclude set-off for disputed/not legally established claims (which is permissible)?>,
  "description": "<brief description>"
}}

Key German terms: "Aufrechnung", "aufrechnen", "Gegenanspruch", "ausgeschlossen", "bestritten", "rechtskräftig festgestellt"."""

EXTRACT_ASSIGNMENT_CLAUSE_PROMPT = """Extract structured data from this German AGB assignment clause for § 309 Nr. 15 BGB analysis.

Clause: {clause_text}

Return this JSON structure:
{{
  "excludes_assignment": <true/false — does the clause exclude assignment (Abtretung)?>,
  "restricts_assignment": <true/false — does it restrict or require consent for assignment?>,
  "applies_to_monetary_claims": <true/false — does the restriction apply to monetary claims (Geldforderungen)?>,
  "description": "<brief description>"
}}

Key German terms: "Abtretung", "abtreten", "Forderung", "übertragen", "Zustimmung", "verboten", "ausgeschlossen"."""

EXTRACT_RETENTION_CLAUSE_PROMPT = """Extract structured data from this German AGB retention rights clause for § 309 Nr. 16 BGB analysis.

Clause: {clause_text}

Return this JSON structure:
{{
  "excludes_retention_right": <true/false — does it exclude the right to withhold performance (Zurückbehaltungsrecht)?>,
  "restricts_retention_right": <true/false — does it restrict this right?>,
  "imposes_advance_performance": <true/false — does it require the counterparty to perform first (Vorleistung)?>,
  "advance_performance_without_security": <true/false — is there no security/counter-obligation for the advance performance?>,
  "description": "<brief description>"
}}

Key German terms: "Zurückbehaltungsrecht", "zurückhalten", "Vorleistung", "Vorkasse", "im Voraus", "ausgeschlossen", "Einrede"."""

EXTRACT_ALL_CLAUSES_PROMPT = """You are analyzing a German AGB (Allgemeine Geschäftsbedingungen) document to extract individual clauses for statutory compliance checking.

Document:
{contract_text}

Extract all individual clauses and classify each one. Return a JSON array:
[
  {{
    "clause_index": <sequential number starting from 1>,
    "clause_text": "<exact text of the clause>",
    "clause_type": "<price, warranty, liability, duration, termination, payment, assignment, set_off, retention, proof, notice_form, deemed_receipt, party_substitution, agent_liability, contractual_penalty, lump_sum_damages, unknown>",
    "section_reference": "<section heading or number if available>",
    "possibly_relevant_prohibitions": ["<e.g. '309_nr_7', '309_nr_8a'>"],
    "reasoning": "<why this classification>"
  }},
  ...
]

Extract each substantive clause as a separate entry. Focus on clauses that could be relevant to § 309 BGB prohibitions:
- Price increase/adjustment clauses → 309 Nr. 1
- Extension of time / Nachfrist → 309 Nr. 2
- Set-off exclusions → 309 Nr. 3
- Mahnung/Fristsetzung waivers → 309 Nr. 4
- Lump-sum damages → 309 Nr. 5
- Contractual penalties → 309 Nr. 6
- Liability exclusions/limitations → 309 Nr. 7
- Warranty/defect clauses → 309 Nr. 8a (sales) or 8b (works)
- Contract duration/termination → 309 Nr. 9
- Party substitution → 309 Nr. 10
- Agent liability → 309 Nr. 11
- Proof burden → 309 Nr. 12
- Form requirements → 309 Nr. 13
- Deemed receipt fictions → 309 Nr. 14
- Assignment exclusions → 309 Nr. 15
- Retention right restrictions → 309 Nr. 16"""
