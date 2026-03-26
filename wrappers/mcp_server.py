# Copyright 2026 Jasper Michieka
# Licensed under the Apache License, Version 2.0
# See LICENSE file for details

"""
Silent Law MCP Server — Middle Ring (Deployment Wrapper)

Thin FastMCP wrapper that imports from silent_law (inner ring) and exposes
four MCP tools for § 309 BGB statutory compliance checking.

This file is ~50 lines of plumbing. All legal intelligence lives in silent_law/.

Tools:
  1. check_clause        — Check a single AGB clause against § 309 BGB
  2. check_contract      — Extract and check all clauses in a contract
  3. explain_prohibition — Return full detail on a specific § 309 prohibition
  4. get_substitution    — What the law substitutes for a void clause

Usage:
  uv run wrappers/mcp_server.py

MCP Client config (.mcp.json):
  {
    "mcpServers": {
      "silent-law": {
        "command": "uv",
        "args": ["--directory", "/path/to/silent-law-mcp", "run", "wrappers/mcp_server.py"]
      }
    }
  }
"""

import json
from typing import Annotated, Optional

from mcp.server.fastmcp import FastMCP

from silent_law.validation.models import (
    ContractType, ClauseType, Regime, GoodsCondition,
    PriceClauseData, NachfristClauseData, SetOffClauseData,
    MahnungClauseData, LumpSumDamagesClauseData, ContractualPenaltyClauseData,
    LiabilityClauseData, WarrantyClauseData, DurationClauseData,
    PartySubstitutionClauseData, AgentLiabilityClauseData, ProofBurdenClauseData,
    NoticeFormClauseData, DeemedReceiptClauseData, AssignmentClauseData,
    RetentionClauseData,
)
from silent_law.validation.checker import check_clause_with_data, aggregate_results
from silent_law.knowledge.loader import (
    get_prohibition, get_prohibition_by_number, get_substitution,
    get_all_prohibitions, get_extraction_hints,
)
from silent_law.reporting.formatter import format_contract_result, render_text_report
from silent_law.extraction.prompts import (
    SYSTEM_PROMPT, CLASSIFY_CLAUSE_PROMPT, EXTRACT_ALL_CLAUSES_PROMPT,
    EXTRACT_LIABILITY_CLAUSE_PROMPT, EXTRACT_WARRANTY_CLAUSE_PROMPT,
    EXTRACT_DURATION_CLAUSE_PROMPT, EXTRACT_PRICE_CLAUSE_PROMPT,
    EXTRACT_SET_OFF_CLAUSE_PROMPT, EXTRACT_ASSIGNMENT_CLAUSE_PROMPT,
    EXTRACT_RETENTION_CLAUSE_PROMPT, PRE_ROUTE_CLAUSE_PROMPT,
    EXTRACT_MULTI_ELEMENT_CLAUSE_PROMPT,
)

def _parse_regime(regime: Optional[str]) -> Regime:
    """Parse regime string to Regime enum, defaulting to B2C_AGB."""
    if regime is None:
        return Regime.B2C_AGB
    try:
        return Regime(regime)
    except ValueError:
        return Regime.B2C_AGB


mcp = FastMCP(
    "silent-law",
    instructions=(
        "Silent Law: § 309 BGB Statutory Compliance Checker. "
        "Checks German AGB (Allgemeine Geschäftsbedingungen) clauses against all 16 "
        "mandatory prohibitions in § 309 BGB. Determines voidness (Nichtigkeit) and "
        "identifies the statutory substitution rule that replaces each void clause. "
        "\n\n"
        "ARCHITECTURE: The LLM extracts structured data from clause text. "
        "Deterministic Python validators make compliance decisions. "
        "The LLM NEVER determines whether a clause is void — only the code does. "
        "\n\n"
        "TOOLS:\n"
        "- check_clause: Check a single clause (you provide extracted data)\n"
        "- check_contract: Full contract analysis (LLM extraction + deterministic validation)\n"
        "- explain_prohibition: Get full detail on any § 309 Nr. X prohibition\n"
        "- get_substitution: What replaces a void clause under § 306 Abs. 2 BGB"
    )
)


def _parse_regime(regime_str: Optional[str]) -> Regime:
    """Parse regime string to Regime enum, defaulting to B2C_AGB."""
    if not regime_str:
        return Regime.B2C_AGB
    try:
        return Regime(regime_str)
    except ValueError:
        # Try case-insensitive match
        for r in Regime:
            if r.value.lower() == regime_str.strip().lower():
                return r
        return Regime.B2C_AGB


# ─── Tool 1: check_clause ─────────────────────────────────────────────────────

@mcp.tool()
def check_clause(
    clause_text: Annotated[str, "The AGB clause text to check (German)"],
    extracted_data_json: Annotated[str, (
        "JSON string mapping prohibition IDs to extracted clause data. "
        "Example: {\"309_nr_8a\": {\"contract_type\": \"Kaufvertrag\", \"is_b2c\": true, "
        "\"limitation_period_months\": 6, \"goods_condition\": \"new\"}} — "
        "Use the extraction prompt templates from the extraction module to produce this. "
        "Supported keys: 309_nr_1 through 309_nr_16. "
        "For multi-violation clauses, include multiple keys and optionally a "
        "\"review_notes\" key with an array of {\"note\": \"...\", \"statutory_pointer\": \"§ 307 BGB\", \"confidence\": 0.5} "
        "for elements outside § 309 scope. "
        "For pre-routing, include a \"scope_classification\" key with "
        "{\"scope\": \"IN_SCOPE_309|OUT_OF_SCOPE_305c|OUT_OF_SCOPE_307|OUT_OF_SCOPE_308|AMBIGUOUS\", "
        "\"confidence\": 0.8, \"reasoning\": \"...\", \"statutory_pointers\": [\"§ 305c BGB\"]}. "
        "OUT_OF_SCOPE_* clauses skip § 309 validation and return NEEDS_REVIEW with correct statutory pointers."
    )],
    regime: Annotated[Optional[str], (
        "Legal regime: 'B2C_AGB' (default), 'B2B', or 'individual'. "
        "B2C_AGB: § 309 violations → VOID with substitution rules. "
        "B2B: same matches → INDICATIVE_VIOLATION (Indizwirkung under § 310 Abs. 1 BGB). "
        "individual: § 309 does not apply — skip validation entirely."
    )] = None,
    clause_type: Annotated[Optional[str], "Clause type hint (e.g. 'warranty', 'liability', 'duration')"] = None,
    extraction_confidence: Annotated[Optional[float], (
        "LLM's self-assessed confidence in the extraction (0.0-1.0). "
        "Below 0.75 (uncalibrated threshold) → NEEDS_REVIEW regardless of extraction content."
    )] = None,
) -> str:
    """
    Check a single AGB clause against relevant § 309 BGB prohibitions.

    The caller (LLM) is responsible for extracting structured data from the clause text
    using the extraction prompts. This function runs deterministic validators on the
    extracted data and returns a structured compliance result.

    Returns JSON with: status (VALID/VOID/NEEDS_REVIEW/INDICATIVE_VIOLATION),
    violations, substitution rules, and full audit trail.

    Note: For reliable, reproducible results, the calling LLM should use temperature=0
    for clause extraction before invoking this tool.

    Example usage by an LLM:
    1. Read the clause text
    2. Use EXTRACT_WARRANTY_CLAUSE_PROMPT to extract structured data (temperature=0)
    3. Call check_clause with the extracted data JSON
    4. Report violations to the user with statutory citations
    """
    try:
        extracted_data = json.loads(extracted_data_json)
    except json.JSONDecodeError as e:
        return json.dumps({"error": f"Invalid JSON in extracted_data_json: {e}"})

    ct = None
    if clause_type:
        try:
            ct = ClauseType(clause_type)
        except ValueError:
            ct = ClauseType.UNKNOWN

    parsed_regime = _parse_regime(regime)

    result = check_clause_with_data(
        clause_text=clause_text,
        extracted_data=extracted_data,
        clause_type=ct,
        regime=parsed_regime,
        extraction_confidence=extraction_confidence,
    )

    output = {
        "clause_text_excerpt": clause_text[:200] + "..." if len(clause_text) > 200 else clause_text,
        "overall_status": result.overall_status.value,
        "knowledge_base_version": result.knowledge_base_version,
        "disclaimer": result.disclaimer,
        "violations": [],
        "indicative_violations": [],
        "needs_review": [],
        "valid_checks": [],
    }

    for v in result.violations:
        output["violations"].append({
            "paragraph": v.paragraph,
            "sub_provision": v.sub_provision_id,
            "severity": v.severity,
            "confidence": v.confidence,
            "reason_de": v.reason_de,
            "reason_en": v.reason_en,
            "extracted_value": v.extracted_value,
            "threshold_applied": v.threshold_applied,
            "checks_performed": v.checks_performed,
            "substitution": {
                "statute": v.substitution_rule,
                "effect_de": v.substitution_effect_de,
                "effect_en": v.substitution_effect_en,
            },
        })

    for iv in result.indicative_violations:
        output["indicative_violations"].append({
            "paragraph": iv.paragraph,
            "sub_provision": iv.sub_provision_id,
            "severity": iv.severity,
            "confidence": iv.confidence,
            "reason_de": iv.reason_de,
            "reason_en": iv.reason_en,
            "extracted_value": iv.extracted_value,
            "threshold_applied": iv.threshold_applied,
            "checks_performed": iv.checks_performed,
            "b2b_note": iv.needs_review_reason,
        })

    for r in result.needs_review:
        output["needs_review"].append({
            "paragraph": r.paragraph,
            "reason": r.needs_review_reason,
            "confidence": r.confidence,
            "checks_performed": r.checks_performed,
        })

    for c in result.valid_checks:
        output["valid_checks"].append({
            "paragraph": c.paragraph,
            "prohibition_id": c.prohibition_id,
            "checks_performed": c.checks_performed,
        })

    return json.dumps(output, ensure_ascii=False, indent=2)


# ─── Tool 2: check_contract ───────────────────────────────────────────────────

@mcp.tool()
def check_contract(
    contract_text: Annotated[str, "Full German AGB contract text to analyze"],
    clauses_json: Annotated[str, (
        "JSON array of pre-extracted clauses with their data. Each element should be: "
        "{\"clause_index\": 1, \"clause_text\": \"...\", \"clause_type\": \"warranty\", "
        "\"extracted_data\": {\"309_nr_8a\": {...}}, \"extraction_confidence\": 0.9}. "
        "For multi-violation clauses, include a \"review_notes\" key in extracted_data. "
        "If you provide this, the tool skips LLM extraction and runs validators directly. "
        "If empty string or '[]', returns extraction prompts for the LLM to use."
    )] = "[]",
    regime: Annotated[Optional[str], (
        "Legal regime for all clauses: 'B2C_AGB' (default), 'B2B', or 'individual'. "
        "B2C_AGB: § 309 violations → VOID. B2B: → INDICATIVE_VIOLATION. "
        "individual: § 309 does not apply."
    )] = None,
    output_format: Annotated[str, "Output format: 'json' or 'text' (default: json)"] = "json",
) -> str:
    """
    Extract and check all AGB clauses in a contract against § 309 BGB.

    Two-phase operation:
    Phase 1 (LLM): Extract individual clauses and their structured data.
      - Use EXTRACT_ALL_CLAUSES_PROMPT to get clause list
      - For each relevant clause, use the appropriate EXTRACT_*_CLAUSE_PROMPT
      - Populate clauses_json with results
    Phase 2 (deterministic): Run validators, aggregate results.

    If clauses_json is empty, returns the extraction prompts to guide Phase 1.
    If clauses_json is populated, runs Phase 2 and returns the compliance report.

    Note: For reliable, reproducible results, the calling LLM should use temperature=0
    for clause extraction before invoking this tool.

    IMPORTANT: Never make a compliance determination yourself.
    Always pass extracted data to this tool and let the validators decide.
    """
    # Phase 1: No clauses provided — return extraction guidance
    if not clauses_json or clauses_json.strip() in ("[]", ""):
        hints = []
        for p in get_all_prohibitions():
            kw = []
            for sub in p.get("sub_provisions", []):
                kw.extend(sub.get("extraction_hints", [])[:3])
            hints.append({
                "prohibition": p["paragraph"],
                "title_en": p["title_en"],
                "keywords": kw[:5],
            })

        return json.dumps({
            "phase": 1,
            "instruction": (
                "No clauses provided. Use the extraction prompts below to extract clause data, "
                "then call check_contract again with clauses_json populated."
            ),
            "extraction_prompt": EXTRACT_ALL_CLAUSES_PROMPT.format(contract_text=contract_text[:500] + "..."),
            "prohibition_keywords": hints,
            "next_step": (
                "1. Use EXTRACT_ALL_CLAUSES_PROMPT with the full contract text\n"
                "2. For each relevant clause, use the appropriate EXTRACT_*_CLAUSE_PROMPT\n"
                "3. Call check_contract again with clauses_json filled"
            ),
        }, ensure_ascii=False, indent=2)

    # Phase 2: Validate provided clauses
    try:
        clauses = json.loads(clauses_json)
    except json.JSONDecodeError as e:
        return json.dumps({"error": f"Invalid JSON in clauses_json: {e}"})

    parsed_regime = _parse_regime(regime)

    clause_results = []
    for clause_dict in clauses:
        clause_text = clause_dict.get("clause_text", "")
        clause_index = clause_dict.get("clause_index")
        clause_type_str = clause_dict.get("clause_type", "unknown")
        extracted_data = clause_dict.get("extracted_data", {})
        clause_confidence = clause_dict.get("extraction_confidence")

        ct = None
        try:
            ct = ClauseType(clause_type_str)
        except ValueError:
            ct = ClauseType.UNKNOWN

        cr = check_clause_with_data(
            clause_text=clause_text,
            extracted_data=extracted_data,
            clause_type=ct,
            clause_index=clause_index,
            regime=parsed_regime,
            extraction_confidence=clause_confidence,
        )
        clause_results.append(cr)

    contract_result = aggregate_results(clause_results, regime=parsed_regime)
    contract_result.contract_text_excerpt = contract_text[:300] + "..." if len(contract_text) > 300 else contract_text

    if output_format == "text":
        return render_text_report(contract_result)
    else:
        return json.dumps(format_contract_result(contract_result), ensure_ascii=False, indent=2)


# ─── Tool 3: explain_prohibition ─────────────────────────────────────────────

@mcp.tool()
def explain_prohibition(
    paragraph_number: Annotated[str, (
        "The § 309 BGB prohibition number to explain. "
        "Examples: '1', '7', '8a', '8b', '9'. "
        "Accepts: '309_nr_8a', '8a', '8', 'Nr. 8a', '§ 309 Nr. 8a BGB'"
    )],
) -> str:
    """
    Return full detail on a specific § 309 BGB prohibition:
    - Full text of the prohibition
    - Conditions for voidness
    - Thresholds where applicable
    - Sub-provisions (lit. a, b, etc.)
    - What the law substitutes for a void clause
    - Cross-references to related BGB sections
    - B2C vs B2B applicability

    Use this when the user asks: "What does § 309 Nr. 8a say?"
    or "Explain the warranty period rules under German AGB law."
    """
    # Normalize input
    num = paragraph_number.strip()
    for prefix in ["§ 309 Nr. ", "§309 Nr.", "§ 309 Nr.", "309 Nr. ", "309_nr_", "Nr. ", "nr_", "nr "]:
        if num.lower().startswith(prefix.lower()):
            num = num[len(prefix):]
            break
    num = num.replace("BGB", "").strip().rstrip(".")

    prohibition = get_prohibition_by_number(num)
    if not prohibition:
        # Try by full ID
        prohibition = get_prohibition(f"309_nr_{num}")

    if not prohibition:
        all_nums = [str(p["number"]) for p in get_all_prohibitions()]
        return json.dumps({
            "error": f"Prohibition '{paragraph_number}' not found.",
            "available": all_nums,
        })

    substitution = get_substitution(prohibition["id"])

    result = {
        "paragraph": prohibition["paragraph"],
        "title_de": prohibition["title_de"],
        "title_en": prohibition["title_en"],
        "summary_de": prohibition.get("summary_de"),
        "summary_en": prohibition.get("summary_en"),
        "sub_provisions": [],
        "applicability": prohibition.get("applicability"),
        "cross_references": prohibition.get("cross_references", []),
        "exception": prohibition.get("exception"),
        "contract_type": prohibition.get("contract_type"),
        "note": prohibition.get("note"),
    }

    for sub in prohibition.get("sub_provisions", []):
        sub_out = {
            "id": sub["id"],
            "description_de": sub.get("description_de"),
            "description_en": sub.get("description_en"),
            "void_condition": sub.get("void_condition"),
        }
        if "threshold" in sub:
            sub_out["threshold"] = sub["threshold"]
        result["sub_provisions"].append(sub_out)

    if substitution:
        rule = substitution.get("substitution_rule", {})
        result["substitution"] = {
            "statute": rule.get("statute"),
            "rule_de": rule.get("rule_de"),
            "rule_en": rule.get("rule_en"),
            "practical_effect_de": rule.get("practical_effect_de"),
            "practical_effect_en": rule.get("practical_effect_en"),
        }
        if "key_thresholds" in rule:
            result["substitution"]["key_thresholds"] = rule["key_thresholds"]

    return json.dumps(result, ensure_ascii=False, indent=2)


# ─── Tool 4: get_substitution ─────────────────────────────────────────────────

@mcp.tool()
def get_substitution_rule(
    prohibition_id: Annotated[str, (
        "The prohibition ID whose substitution rule to retrieve. "
        "Examples: '309_nr_7', '309_nr_8a', '309_nr_9'. "
        "Also accepts: '8a', 'Nr. 7', '§ 309 Nr. 8a'"
    )],
    void_clause_text: Annotated[Optional[str], "The void clause text for context (optional)"] = None,
) -> str:
    """
    Return what the law substitutes in place of a void § 309 BGB clause.

    When a clause violates § 309 BGB, it is void (nichtig). Under § 306 BGB,
    the contract otherwise remains effective and the void clause is replaced
    by the applicable statutory default law (§ 306 Abs. 2 BGB).

    This tool returns:
    - The replacing statute(s)
    - The practical legal effect of the substitution
    - In German (for legal professionals) and English

    Example: A void 6-month warranty clause under § 309 Nr. 8a is replaced
    by the 24-month statutory warranty period under § 438 Abs. 1 Nr. 3 BGB.
    """
    # Normalize
    num = prohibition_id.strip()
    for prefix in ["§ 309 Nr. ", "§309 Nr.", "309 Nr. ", "309_nr_", "Nr. ", "nr_"]:
        if num.lower().startswith(prefix.lower()):
            num = num[len(prefix):]
            break
    num = num.replace("BGB", "").strip()

    full_id = f"309_nr_{num}" if not num.startswith("309_nr_") else num
    substitution = get_substitution(full_id)

    if not substitution:
        # Try by number
        prohibition = get_prohibition_by_number(num)
        if prohibition:
            substitution = get_substitution(prohibition["id"])

    if not substitution:
        return json.dumps({
            "error": f"Substitution rule for '{prohibition_id}' not found.",
            "general_rule": (
                "Under § 306 Abs. 2 BGB, void AGB clauses are replaced by the applicable "
                "statutory default law (dispositives Gesetzesrecht). The contract otherwise "
                "remains effective under § 306 Abs. 1 BGB."
            )
        })

    rule = substitution.get("substitution_rule", {})
    out = {
        "prohibition": substitution["paragraph"],
        "void_clause_context": void_clause_text[:200] + "..." if void_clause_text and len(void_clause_text) > 200 else void_clause_text,
        "general_principle": {
            "statute": "§ 306 BGB",
            "rule_en": (
                "The void clause is replaced by applicable statutory default law. "
                "The contract otherwise remains effective (§ 306 Abs. 1 BGB)."
            ),
        },
        "specific_substitution": {
            "replacing_statute": rule.get("statute"),
            "rule_de": rule.get("rule_de"),
            "rule_en": rule.get("rule_en"),
            "practical_effect_de": rule.get("practical_effect_de"),
            "practical_effect_en": rule.get("practical_effect_en"),
        },
    }
    if "key_thresholds" in rule:
        out["specific_substitution"]["key_thresholds"] = rule["key_thresholds"]

    return json.dumps(out, ensure_ascii=False, indent=2)


# ─── Entry point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    # --http or --sse flag → run as HTTP server on port 8000 (for browser/inspector access)
    # default → stdio (for MCP clients: Claude Desktop, Claude Code, Cursor, etc.)
    if "--http" in sys.argv or "--sse" in sys.argv:
        mcp.run(transport="streamable-http")
    else:
        mcp.run()
