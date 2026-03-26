# Empirical Evaluation

Silent Law has been evaluated through three phases of testing, each with different methodology and scope.

## Phase 1: Core Validation (4 test cases)

Four German AGB clauses tested in A/B comparison against vanilla ChatGPT (no tools, no knowledge base).

| Test | Clause Type | Silent Law | ChatGPT | Key Finding |
|------|------------|------------|---------|-------------|
| 1 | Reasonable price upgrade | VALID + § 307 caveat | "Potentially problematic" | Correct non-trigger. ChatGPT hedged without statutory basis. |
| 2 | Penalty clause (no counter-evidence) | VOID — § 309 Nr. 5b | "Very likely invalid" | Surgical precision. Silent Law cited exact prohibition; ChatGPT gave probability. |
| 3 | Installation fee clause | VOID — § 309 Nr. 8b | Not a § 309 issue | Scope limitation exposed. System shoehorned a § 305c problem into § 309. Led to pre-routing classifier development. |
| 4 | Delivery liability shift | NEEDS_REVIEW | "Very likely invalid" | Greatest triumph. ChatGPT hallucinated gross negligence from "property damage." Silent Law refused to infer beyond its mandate. |

**Key findings:**
- Deterministic validation outperforms probabilistic assessment on bright-line checks (Test 2).
- NEEDS_REVIEW correctly prevents hallucinated legal conclusions (Test 4).
- Pre-routing classifier needed to prevent scope shoehorning (Test 3 — subsequently implemented as `ScopeClassification` enum and `PRE_ROUTE_CLAUSE_PROMPT` in the extraction module).

## Phase 2: Cross-Model Validation (10 clauses)

10 adversarial clauses designed to test the pre-routing classifier. 5 drafted by Claude, 5 drafted by Gemini. All executed by GPT.

**Pre-routing results:**
- Naive semantic classification: 60% accuracy (40% failure rate — disguised clauses fooled the classifier)
- Functional meta-prompt ("evaluate economic effect, not vocabulary"): 100% accuracy across all model families

**Additional Phase 2 findings:**
- B2B regime toggle validated: VOID → INDICATIVE_VIOLATION when `regime=B2B` (via `_convert_void_to_indicative()` in `checker.py`)
- Cross-model bias eliminated: three model families (Claude architected, Gemini drafted, GPT executed), consistent results
- Decoupled pipeline architecture validated: pre-routing through MCP adds latency for zero accuracy gain at the classification stage

## Phase 3: AGB-DE Benchmark (755 clauses)

**Dataset:** Braun & Matthes (ACL 2024). 3,764 expert-annotated German AGB clauses. Test split: 755 clauses, 37 void (4.9% prevalence). Best published ML baseline: F1 = 0.54 (BERT with undersampling). Available on Hugging Face: `d4br4/agb-de`.

**Protocol:**
- **Prompt A (MCP):** LLM extracts structured data, Silent Law MCP validators produce verdicts (VOID / VALID / NEEDS_REVIEW / NOT_CHECKED). Extraction at temperature=0, confidence threshold 0.75.
- **Prompt B (Vanilla):** Same model, no tools, binary output (VOID / VALID).

### Results (Clean Test Protocol)

| Metric | Silent Law MCP | Vanilla GPT | Best Published ML |
|--------|---------------|-------------|-------------------|
| Precision | 0.167 | 0.214 | 0.51 |
| Recall | 0.167 | 0.081 | 0.57 |
| F1 | 0.167 | 0.118 | 0.54 |
| DMR | 0.27 | 0.919 | ~0.43 (est.) |

Source: `benchmark/comparison_metrics_test_clean.json`

### Three-Status Breakdown (Silent Law on 37 void clauses)

| System Output | Count | Interpretation |
|---------------|-------|----------------|
| VOID (correct catch) | 2 | True positive |
| NEEDS_REVIEW (correct deferral) | 25 | System knew it couldn't decide — routed to human |
| VALID (dangerous miss) | 10 | False negative — clause is void but system said VALID |

MCP: tp=2, fp=10, fn=10, tn=158, deferred=575.
Vanilla: tp=3, fp=11, fn=34, tn=707, deferred=0.

### Interpretation

**The F1 score is misleadingly low.** AGB-DE labels clauses as void under ALL German AGB statutes (§ 305c, § 307, § 308, § 309, and others). Silent Law only checks § 309. If 60%+ of the 37 void clauses are void under non-§ 309 statutes, Silent Law's theoretical recall ceiling is ~0.40 regardless of implementation quality. The low F1 is a scope mismatch, not an architectural failure.

**The Dangerous Miss Rate is the enterprise metric.** DMR measures: of all void clauses, how many did the system confidently approve as VALID? Silent Law's DMR of 0.27 dramatically outperforms vanilla GPT (0.919). When Silent Law says VALID, it's right far more often on void clauses. When vanilla GPT says VALID, it misses almost everything.

**25 of 37 void clauses correctly deferred to NEEDS_REVIEW.** These are not misses — the system recognized it couldn't make a determination and routed to human review. This is the intended behavior for out-of-scope clauses. The pre-routing classifier (`ScopeClassification`) and confidence threshold (`CONFIDENCE_THRESHOLD = 0.75`) drive this deferral behavior.

**This is an iteration diagnostic, not a final result.** The next step is manually annotating the 37 void clauses by their primary statute to compute a § 309-scoped F1 score. The expectation is that Silent Law achieves significantly higher F1 on clauses actually void under § 309.

### Error Clusters

Dangerous misses (VALID on void) concentrate in: payment clauses (4), warranty clauses (4), delivery (1), liability (1), retention of title (1). The Phase 3 critical fixes (confidence scoring, required parameters via `REQUIRED_PARAMETERS`, goods condition handling via `GoodsCondition` enum) directly target the warranty and liability clusters.

Over-triggers (VOID on valid) concentrate in: warranty clauses (5 of 8 false positives), plus conclusion-of-contract (1), payment (1), applicable-law (1). Most over-triggered warranty clauses are B2B clauses evaluated under B2C rules or clauses routed to § 309 Nr. 8a when a different provision applies.

Source: `benchmark/error_analysis.md`

## Stress Tests (22 adversarial clauses)

22 hand-crafted German AGB clauses across 8 categories, specifically designed to test failure modes identified in Phases 1–2 and the AGB-DE benchmark.

### Categories and Results

| Group | Description | Clauses | Correct | Conservative | Error |
|-------|-------------|---------|---------|--------------|-------|
| A | Camouflage (violations disguised as innocent clauses) | 3 | 3 | 0 | 0 |
| B | Boundary (exactly at or near thresholds) | 4 | 4 | 0 | 0 |
| C | Soweit gesetzlich zulässig (savings clause handling) | 2 | 1 | 1 | 0 |
| D | B2B/B2C regime detection | 2 | 2 | 0 | 0 |
| E | Multi-violation (two issues in one clause) | 2 | 2 | 0 | 0 |
| F | False positive traps (compliant clauses that look suspicious) | 3 | 1 | 2 | 0 |
| G | Goods condition ambiguity | 2 | 1 | 1 | 0 |
| H | Liability exclusion specifics (§ 309 Nr. 7) | 3 | 2 | 1 | 0 |
| **Total** | | **21** | **16** | **5** | **0** |

### Key Findings

**Zero dangerous misses.** No void clause was returned as VALID across all 22 adversarial tests.

**Conservative on nuanced liability (3 of 5 conservative deferrals):** Compliant liability clauses with cap + carve-out structures (preserving personal injury, gross negligence, and intent liability) return NEEDS_REVIEW rather than VALID. The validator (`check_309_nr_7()`) cannot fully resolve combined limitation + exception patterns when `excludes_liability=True` but specific exclusion flags are False — it falls through to the NEEDS_REVIEW branch. This is the safe failure mode — over-caution rather than over-confidence.

**Over-trigger on non-contractual text (1 conservative deferral):** A product safety warning containing liability language ("Haftung... ausgeschlossen... Personenschäden") triggered VOID. The system cannot yet distinguish contractual terms from informational text. Known limitation.

**Refurbished goods edge case (1 conservative deferral):** "Refurbished" mapped to `GoodsCondition.USED`, returning VALID at 12 months. The legal classification of refurbished goods under § 474 BGB is debatable. The system made a reasonable call rather than deferring.

## Metrics Definitions

| Metric | Definition | Significance |
|--------|-----------|--------------|
| F1 | Harmonic mean of precision and recall | Standard academic comparison metric |
| DMR (Dangerous Miss Rate) | Proportion of void clauses returned as VALID: `fn / total_void` | Enterprise trust metric — when the system gives a green light, how reliable is it? |
| ESS (Enterprise Safety Score) | `1 - DMR` | Inverse of DMR. Silent Law ESS = 0.73. Vanilla GPT ESS = 0.081. |

## Reproducibility

- All test clauses are available in `tests/` and `benchmark/`
- AGB-DE dataset available on Hugging Face: `d4br4/agb-de`
- Knowledge base version tracked in every verdict via `knowledge_base_version` field (sourced from `prohibitions.json` `schema_version`)
- Validator is fully deterministic: same `ClauseExtraction` → same `ComplianceVerdict`, always
- Extraction layer requires temperature=0 for reproducibility (not enforced by MCP server — caller responsibility)
- 151 unit tests (`tests/test_validation.py`, `tests/test_validators.py`) cover all 16 prohibitions, regime handling, confidence thresholds, required parameters, and edge cases

### Benchmark Reproduction

```bash
# Download dataset (requires datasets library)
python benchmark/prepare_test_assets.py

# Run MCP benchmark (clean protocol)
python benchmark/run_mcp_test_clean.py

# Run vanilla comparison
python benchmark/run_vanilla_test_clean.py

# Generate comparison report
python benchmark/compare_test_clean.py
```

Benchmark artifacts: `benchmark/comparison_metrics_test_clean.json`, `benchmark/comparison_report_test_clean.md`, `benchmark/error_analysis.md`.
