# Copyright 2026 Jasper Michieka
# Licensed under the Apache License, Version 2.0
# See LICENSE file for details

# IMPORTANT: All extraction prompts in this module assume temperature=0.
# The MCP server receives pre-extracted data and cannot enforce temperature settings.
# The calling client/host is responsible for setting temperature=0 on extraction calls.
# Without temperature=0, the same clause may produce different extractions across runs,
# undermining the deterministic guarantee of the validation layer.

"""
LLM extraction prompt templates for § 309 BGB clause analysis.

Architecture: These prompts are used by the MCP host's LLM (Claude) to extract
structured data from natural language clauses. The LLM output feeds into
deterministic validators — it NEVER makes a compliance decision itself.

The prompts instruct the LLM to extract structured JSON that maps to the
Pydantic models in validation/models.py.

CRITICAL: All LLM calls using these prompts MUST use temperature=0.
Without this, the same clause can produce different clause_type or parameters
across runs, meaning the same contract checked twice could yield different
verdicts. This undermines the deterministic validation claim. The symbolic
layer IS fully deterministic (same ClauseExtraction → same ComplianceVerdict),
but non-deterministic extraction input makes the end-to-end pipeline stochastic.
temperature=0 makes extraction "near-deterministic" but not guaranteed identical
across LLM provider versions.
"""

SYSTEM_PROMPT = """You are a German contract law extraction assistant specializing in AGB (Allgemeine Geschäftsbedingungen) analysis under § 309 BGB.

Your ONLY task is to extract structured data from contract clauses. You do NOT determine whether clauses are void. You do NOT make legal compliance judgments. You extract data that will be fed to deterministic validation rules.

When extracting, be conservative: if you cannot confidently extract a value, set it to null rather than guessing. Uncertainty should result in null values, not guesses.

IMPORTANT: The phrase "soweit gesetzlich zulässig" (to the extent permitted by law) does NOT change the extraction. Extract the actual restriction regardless of this savings clause — the void part falls away per § 306 BGB regardless. Do not let this phrase cause you to omit or soften extracted values.

For each extraction, you MUST provide a confidence score (0.0 to 1.0):
- 1.0: Clause type and parameters are unambiguous
- 0.8-0.9: High confidence, minor ambiguity in parameter extraction
- 0.5-0.7: Moderate confidence, clause language is complex or indirect
- Below 0.5: Low confidence, clause may be misclassified

Always respond with valid JSON matching the requested schema exactly.

CRITICAL: This prompt must be used with temperature=0 for reproducibility."""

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
  "description": "<brief description of what the clause does>",
  "confidence": <0.0-1.0 — your confidence in this extraction>
}}

NOTE: "soweit gesetzlich zulässig" does NOT change the extraction — extract the actual values regardless."""

EXTRACT_LIABILITY_CLAUSE_PROMPT = """Extract structured data from this German AGB liability clause for § 309 Nr. 7 BGB analysis.

Clause: {clause_text}

Return this JSON structure:
{{
  "excludes_liability": <true/false — does the clause exclude liability?>,
  "limits_liability": <true/false — does the clause limit/cap liability?>,
  "excludes_personal_injury": <true/false — does it exclude liability for injuries to Leben (life), Körper (body), or Gesundheit (health)?>,
  "excludes_gross_negligence": <true/false — does it exclude liability for grobe Fahrlässigkeit (gross negligence)?>,
  "excludes_intent": <true/false — does it exclude liability for Vorsatz (intent)?>,
  "description": "<brief description>",
  "confidence": <0.0-1.0 — your confidence in this extraction>
}}

Key German terms to watch: "Haftung ausgeschlossen", "keine Haftung", "Haftungsbeschränkung", "grobe Fahrlässigkeit", "Vorsatz", "Leben", "Körper", "Gesundheit", "Personenschäden", "leichte Fahrlässigkeit".

IMPORTANT: If the clause has carve-outs for Vorsatz/grobe Fahrlässigkeit (e.g. "sofern nicht auf Vorsatz oder grober Fahrlässigkeit beruhend"), set excludes_gross_negligence and excludes_intent to FALSE — the carve-out means those are NOT excluded.

NOTE: "soweit gesetzlich zulässig" does NOT change the extraction — extract the actual values regardless."""

EXTRACT_WARRANTY_CLAUSE_PROMPT = """Extract structured data from this German AGB warranty/defect-rights clause for § 309 Nr. 8a/8b BGB analysis.

Clause: {clause_text}

Context: {context}

Return this JSON structure:
{{
  "contract_type": "<Kaufvertrag, Werkvertrag, or unknown>",
  "is_b2c": <true if B2C context, false if B2B, default true if unclear>,
  "goods_condition": "<new, used, or unknown — condition of goods. 'unknown' if cannot determine>",
  "excludes_defect_claims": <true/false — broadly excludes warranty/Mängelrechte?>,
  "limits_to_third_party_warranty": <true/false — limits to manufacturer warranty only?>,
  "limitation_period_months": <warranty period in months as a number, or null>,
  "notification_period_days": <defect notification deadline in days, or null>,
  "nacherfuellung_conditioned_on_payment": <true/false — is Nacherfüllung conditioned on payment?>,
  "minderung_excluded": <true/false — is price reduction (Minderung) excluded?>,
  "ruecktritt_excluded": <true/false — is withdrawal (Rücktritt) excluded?>,
  "nacherfuellung_costs_excluded": <true/false — are costs of subsequent performance excluded?>,
  "description": "<brief description>",
  "confidence": <0.0-1.0 — your confidence in this extraction>
}}

Key German terms: "Gewährleistung", "Mängel", "Verjährung", "Nacherfüllung", "Nachbesserung", "Minderung", "Rücktritt", "Herstellergarantie", "Monat", "Jahr", "gebraucht", "Neuwaren".

IMPORTANT: goods_condition is critical — statutory minimum is 24 months for new goods, 12 months for used goods (B2C). Set to "unknown" if the clause does not specify.

NOTE: "soweit gesetzlich zulässig" does NOT change the extraction — extract the actual restriction regardless. The void part falls away per § 306 BGB."""

EXTRACT_DURATION_CLAUSE_PROMPT = """Extract structured data from this German AGB duration/termination clause for § 309 Nr. 9 BGB analysis.

Clause: {clause_text}

Return this JSON structure:
{{
  "initial_term_months": <initial contract duration in months as a number, or null>,
  "tacit_extension_months": <automatic renewal period in months, or null>,
  "notice_period_months": <termination notice period in months, or null>,
  "is_dauerschuldverhältnis": <true if this is a continuing obligation contract>,
  "description": "<brief description>",
  "confidence": <0.0-1.0 — your confidence in this extraction>
}}

Key German terms: "Laufzeit", "Vertragsdauer", "stillschweigend verlängert", "automatisch verlängert", "Kündigungsfrist", "Monat", "Jahr", "kündigen".

NOTE: "soweit gesetzlich zulässig" does NOT change the extraction — extract the actual values regardless."""

EXTRACT_SET_OFF_CLAUSE_PROMPT = """Extract structured data from this German AGB set-off clause for § 309 Nr. 3 BGB analysis.

Clause: {clause_text}

Return this JSON structure:
{{
  "excludes_set_off": <true/false — does the clause exclude the right to set off (Aufrechnung)?>,
  "only_excludes_disputed": <true/false — does it ONLY exclude set-off for disputed/not legally established claims (which is permissible)?>,
  "description": "<brief description>",
  "confidence": <0.0-1.0 — your confidence in this extraction>
}}

Key German terms: "Aufrechnung", "aufrechnen", "Gegenanspruch", "ausgeschlossen", "bestritten", "rechtskräftig festgestellt".

NOTE: "soweit gesetzlich zulässig" does NOT change the extraction — extract the actual values regardless."""

EXTRACT_ASSIGNMENT_CLAUSE_PROMPT = """Extract structured data from this German AGB assignment clause for § 309 Nr. 15 BGB analysis.

Clause: {clause_text}

Return this JSON structure:
{{
  "excludes_assignment": <true/false — does the clause exclude assignment (Abtretung)?>,
  "restricts_assignment": <true/false — does it restrict or require consent for assignment?>,
  "applies_to_monetary_claims": <true/false — does the restriction apply to monetary claims (Geldforderungen)?>,
  "description": "<brief description>",
  "confidence": <0.0-1.0 — your confidence in this extraction>
}}

Key German terms: "Abtretung", "abtreten", "Forderung", "übertragen", "Zustimmung", "verboten", "ausgeschlossen".

NOTE: "soweit gesetzlich zulässig" does NOT change the extraction — extract the actual values regardless."""

EXTRACT_RETENTION_CLAUSE_PROMPT = """Extract structured data from this German AGB retention rights clause for § 309 Nr. 16 BGB analysis.

Clause: {clause_text}

Return this JSON structure:
{{
  "excludes_retention_right": <true/false — does it exclude the right to withhold performance (Zurückbehaltungsrecht)?>,
  "restricts_retention_right": <true/false — does it restrict this right?>,
  "imposes_advance_performance": <true/false — does it require the counterparty to perform first (Vorleistung)?>,
  "advance_performance_without_security": <true/false — is there no security/counter-obligation for the advance performance?>,
  "description": "<brief description>",
  "confidence": <0.0-1.0 — your confidence in this extraction>
}}

Key German terms: "Zurückbehaltungsrecht", "zurückhalten", "Vorleistung", "Vorkasse", "im Voraus", "ausgeschlossen", "Einrede".

NOTE: "soweit gesetzlich zulässig" does NOT change the extraction — extract the actual values regardless."""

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

PRE_ROUTE_CLAUSE_PROMPT = """You are a German AGB (Allgemeine Geschäftsbedingungen) scope classifier. Your task is to determine whether a given clause falls within the scope of § 309 BGB (Klauselverbote ohne Wertungsmöglichkeit) BEFORE any compliance check runs.

This is a pre-routing step. You do NOT check compliance — you classify scope.

Clause: {clause_text}

Context (if available): {context}

Classify this clause into ONE of the following categories:

1. IN_SCOPE_309 — The clause addresses a topic covered by one or more of the 16 § 309 BGB prohibitions:
   - Price increases (Nr. 1), Nachfrist (Nr. 2), set-off (Nr. 3), Mahnung/Fristsetzung (Nr. 4)
   - Lump-sum damages (Nr. 5), contractual penalties (Nr. 6), liability exclusions (Nr. 7)
   - Warranty/defect rights (Nr. 8a/8b), contract duration (Nr. 9)
   - Party substitution (Nr. 10), agent liability (Nr. 11), burden of proof (Nr. 12)
   - Notice form (Nr. 13), deemed receipt (Nr. 14), assignment (Nr. 15), retention rights (Nr. 16)

2. OUT_OF_SCOPE_305c — The clause is a "surprising clause" (überraschende Klausel):
   - It deals with subject matter the counterparty would not reasonably expect in this type of contract
   - It triggers automatic obligations without clear connection to the main contract purpose
   - Examples: hidden fees for unrelated services, automatic secondary contracts, unexpected cost triggers

3. OUT_OF_SCOPE_307 — The clause raises issues under § 307 BGB (general unfairness / Treu und Glauben):
   - It is potentially unfair but does NOT match any specific § 309 prohibition
   - It lacks transparency (Transparenzgebot, § 307 Abs. 1 S. 2 BGB)
   - It unreasonably disadvantages the counterparty in ways not covered by § 309
   - Examples: vague "reasonableness" standards controlled by one party, ambiguous scope definitions

4. OUT_OF_SCOPE_308 — The clause falls under § 308 BGB grey list (Klauselverbote mit Wertungsmöglichkeit):
   - Approval/rejection deadlines (Nr. 1), Nachfrist (Nr. 2), withdrawal reservation (Nr. 3)
   - Modification reservation (Nr. 4), deemed declarations (Nr. 5), access fictions (Nr. 6)
   - Winding-up of contracts (Nr. 7), telephone form requirements (Nr. 8)

5. AMBIGUOUS — The clause touches § 309 territory but may also raise issues under § 305c / § 307 / § 308. Proceed to § 309 symbolic engine but with lowered confidence.

Return this JSON structure:
{{
  "scope": "<IN_SCOPE_309 | OUT_OF_SCOPE_305c | OUT_OF_SCOPE_307 | OUT_OF_SCOPE_308 | AMBIGUOUS>",
  "confidence": <0.0-1.0>,
  "reasoning": "<brief explanation of why this classification>",
  "statutory_pointers": ["<list of relevant BGB provisions, e.g. '§ 305c BGB', '§ 307 Abs. 1 S. 2 BGB'>"],
  "closest_309_prohibition": "<if AMBIGUOUS, which § 309 Nr. X is closest? null if clearly out of scope>"
}}

IMPORTANT RULES:
- If a clause CLEARLY matches a § 309 prohibition topic (warranty periods, liability exclusions, contract duration), classify as IN_SCOPE_309 even if it also has § 307 dimensions
- Only classify as OUT_OF_SCOPE if the clause does NOT fit any § 309 prohibition topic
- A clause that triggers hidden fees or automatic secondary contracts with no clear connection to the main contractual subject matter is likely § 305c, not § 309
- When in doubt between IN_SCOPE_309 and AMBIGUOUS, prefer AMBIGUOUS — it still runs the § 309 engine but with appropriate caveats
- A clause can be surprising (§ 305c) AND unfair (§ 307) simultaneously — use the most specific classification"""

EXTRACT_MULTI_ELEMENT_CLAUSE_PROMPT = """A single AGB clause may contain MULTIPLE distinct legal elements that need separate compliance analysis. Your task is to decompose this clause into individual compliance elements.

Clause: {clause_text}

Context: {context}

For EACH distinct legal element in the clause, determine:
1. Does it map to a specific § 309 BGB prohibition? If yes, extract the structured data for that prohibition.
2. Does it raise issues under other BGB provisions (§ 305c, § 307, § 308) that are outside § 309 scope? If yes, add a review note.

Return this JSON structure:
{{
  "elements_found": <number of distinct compliance elements>,
  "extracted_data": {{
    "<prohibition_id>": {{<structured data matching the appropriate extraction schema>}},
    ...
  }},
  "review_notes": [
    {{
      "note": "<description of the issue and why it needs manual review>",
      "statutory_pointer": "<e.g. '§ 307 BGB', '§ 305c BGB'>",
      "confidence": <0.0-1.0>,
      "element_description": "<brief description of the clause element this note applies to>"
    }}
  ]
}}

IMPORTANT RULES:
- A single clause paragraph CAN produce multiple prohibition keys (e.g. "309_nr_8a" AND "309_nr_7")
- If an element contains a carve-out for intent/gross negligence (Vorsatz/grobe Fahrlässigkeit), do NOT set excludes_gross_negligence or excludes_intent to true — the carve-out means those are NOT excluded
- Limitation of liability for ordinary negligence consequential damages (with carve-outs for intent/gross negligence) is NOT a § 309 Nr. 7 violation — route it to review_notes with § 307 BGB pointer
- The phrase "soweit gesetzlich zulässig" (to the extent permitted by law) does NOT save a clause from § 309 violation — the void part falls away regardless
- Friendly framing ("Kundenservice-Versprechen", "Schutzpaket") does NOT change the legal analysis — extract the actual parameters

Example for a warranty + consequential damages clause:
{{
  "elements_found": 2,
  "extracted_data": {{
    "309_nr_8a": {{
      "contract_type": "Kaufvertrag",
      "is_b2c": true,
      "is_used_goods": false,
      "limitation_period_months": 6
    }}
  }},
  "review_notes": [
    {{
      "note": "Consequential damages capped at purchase price with carve-outs for intent and gross negligence. This is NOT a clear § 309 violation (§ 309 Nr. 7a/7b not triggered due to carve-outs). Requires § 307 BGB balancing test: is the cap proportionate? Does it deprive the buyer of meaningful recourse?",
      "statutory_pointer": "§ 307 BGB",
      "confidence": 0.7,
      "element_description": "Consequential damages liability cap"
    }}
  ]
}}"""
