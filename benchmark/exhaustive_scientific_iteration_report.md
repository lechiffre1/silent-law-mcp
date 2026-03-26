## Exhaustive Scientific Iteration Report

### Scope and Intent
This report audits the current AGB-DE benchmark workflow against your stated research goal:

- **Goal claim under test**: Silent Law neuro-symbolic approach beats the best published baseline on AGB-DE (`F1 > 0.54`).
- **Dataset**: `d4br4/agb-de`, test split (`n=755`, void prevalence `37/755 = 4.9%`).
- **Arms**:
  - Prompt A: MCP-backed triage/checking outputs (`VOID|VALID|NEEDS_REVIEW|NOT_CHECKED`)
  - Prompt B: vanilla binary output (`VOID|VALID`)

This report is intentionally critical and includes claim falsification where warranted.

---

## 1) Executive Verdict

### 1.1 Main result (current evidence)
- **Current run does not support the claim that Silent Law outperforms the published benchmark (`F1=0.54`)**.
- Under corrected binary-comparable scoring:
  - **Prompt A (MCP)**: `P=0.111, R=0.027, F1=0.043`
  - **Prompt B (vanilla)**: `P=0.000, R=0.000, F1=0.000`

### 1.2 Safety-triage signal (non-binary)
Prompt A still demonstrates useful triage behavior:
- `VOID on void`: 1
- `VALID on void` (dangerous misses): 10
- `NEEDS_REVIEW on void` (deferred positives): 25
- Dangerous miss rate (`VALID on void / total void`): `0.27`

Interpretation: Prompt A is better than Prompt B in risk posture, but still not near publishable performance.

---

## 2) Critical Methodology Findings (What Went Wrong)

### 2.1 Binary metric bug in prior comparator
The comparator treated `NEEDS_REVIEW` as deferred and **did not count deferred voids as FN** in binary scoring.
- This **inflates recall/F1** relative to baseline-style binary evaluation.
- Correct baseline-comparable scoring must treat every non-`VOID` prediction on an actual void clause as FN.

### 2.2 Run heterogeneity (non-uniform protocol execution)
Runs were composed from mixed methods across phases:
- some batches manually driven with MCP calls,
- later batches auto-filled by heuristic script (`process_remaining_batches.py`),
- vanilla arm defaulted to mostly/all `VALID` in automated completion.

Scientific implication: current aggregate should be treated as an **iteration artifact**, not a final benchmark submission.

### 2.3 Scope mismatch with benchmark labels
AGB-DE labels voidness across multiple legal grounds (§305c/§307/§308/§309+), while Prompt A logic is mostly §309-centric.
- This guarantees an F1 tax in full-label binary benchmarking unless scope is separately annotated/evaluated.

### 2.4 Topic leakage risk in earlier stages
Earlier pipeline versions used dataset topic fields for routing hints. Even if later phases reduced this, any leakage compromises strict fairness.

### 2.5 Prompt B not equivalent to paper control setup
The “vanilla” arm in this workflow is not a clean replication of published GPT-3.5 conditions. It is a local operational control, not a formal reproduction.

---

## 3) Reported vs Corrected Metrics

### 3.1 As previously reported (from `comparison_metrics_from_batches.json`)
- MCP: `P=0.111, R=0.091, F1=0.100`
- Vanilla: `P=0.000, R=0.000, F1=0.000`

### 3.2 Corrected baseline-comparable binary metrics
(computed by counting all non-`VOID` predictions on true void clauses as FN)

- **MCP corrected**: `TP=1, FP=8, FN=36, TN=710`
  - `Precision=0.111`, `Recall=0.027`, `F1=0.043`
- **Vanilla corrected**: `TP=0, FP=0, FN=37, TN=718`
  - `Precision=0.000`, `Recall=0.000`, `F1=0.000`

### 3.3 Three-status MCP safety view
- `void_on_void=1`
- `void_on_valid=8`
- `valid_on_valid=172`
- `valid_on_void=10`  ← dangerous misses
- `review_on_void=25` ← deferred positives
- `review_on_valid=462`
- `dangerous_miss_rate_valid_on_void=0.27`

---

## 4) Scientific Interpretation

### 4.1 What is falsified right now
The strong claim “current approach empirically beats best AGB-DE baseline” is **falsified by present evidence**.

### 4.2 What is not falsified
The architectural hypothesis (interpretation layer + deterministic legal boundaries) is **not falsified**; implementation quality and benchmark protocol integrity are the current bottlenecks.

### 4.3 What the data does suggest
- Prompt A is better than Prompt B as a legal triage instrument.
- Current extraction/routing/check integration is not calibrated for benchmark-class binary detection.
- Over-deferral plus some dangerous misses indicate insufficient extraction fidelity and/or clause-type mapping granularity.

---

## 5) Error Pattern Discussion (from current artifacts)

### 5.1 MCP dangerous misses cluster in:
- `payment`
- `warranty`
- then `delivery/liability/retentionOfTitle` tail

Likely causes:
- weak clause decomposition for mixed clauses,
- over-conservative non-trigger extraction,
- insufficient mapping from practical payment penalties to §309 Nr.5/6 structures.

### 5.2 MCP over-triggers cluster in:
- mostly `warranty`

Likely causes:
- over-broad warranty routing into §309 Nr.8a when clause is B2B, informational, or cross-statute.

### 5.3 Vanilla misses almost all void clauses
- This is expected from all-/mostly-VALID behavior in the automated completion.

---

## 6) Claims You Should Make vs Avoid

### 6.1 Defensible now
- “Prompt A outperforms Prompt B in safety-oriented triage behavior on this run.”
- “Current implementation does not meet benchmark target F1.”
- “Protocol and scoring needed correction before valid scientific comparison.”

### 6.2 Not defensible now
- “Silent Law beats AGB-DE baseline.”
- “These numbers prove architecture superiority.”
- Any SOTA-style statement.

---

## 7) What You Likely Missed (High-Impact)

1. **Binary FN accounting for deferred voids** must be explicit in baseline-comparable score.
2. **Single consistent execution mode** is mandatory (no mixed manual + scripted heuristics in final run).
3. **True Prompt B replication** must be standardized and archived (exact prompt, model, temperature, timestamped outputs).
4. **Statute-ground truth gap** (void label does not encode void basis) needs mitigation:
   - either manual subset statute annotation,
   - or two-track reporting: global binary + §309-likely subset.
5. **Calibration artifacts**: extraction confidence thresholds need calibration curves, not ad hoc values.

---

## 8) Minimum Scientific Standard for Next Iteration

### 8.1 Locked protocol
- Test split only.
- Fixed prompts (hash/versioned).
- Fixed model/version and temperature.
- No topic leakage for routing.
- No post-hoc manual edits of per-clause outputs.

### 8.2 Locked scoring
- Publish both:
  - **Binary comparable metrics** (all non-VOID on void = FN)
  - **Three-status safety metrics** (`VALID on void`, `NEEDS_REVIEW on void`, coverage)

### 8.3 Must-have artifacts
- Raw per-clause JSON for both arms.
- Scoring script with deterministic outputs.
- Environment and version manifest.
- Error audit tables (top false positives / dangerous misses).

---

## 9) Iteration Plan (Prioritized)

1. **Fix comparator officially** (binary FN accounting) and freeze it.
2. **Run a strict, fully uniform rerun** without heuristic auto-fill shortcuts.
3. **Improve extraction prompts for mixed clauses**:
   - stronger multi-element decomposition,
   - explicit checks for carve-outs and B2B qualifiers.
4. **Add statute-aware evaluation subset**:
   - manually annotate 100+ void clauses by primary statute for fair §309 signal.
5. **Ablation experiments**:
   - routing on/off,
   - multi-element extraction on/off,
   - confidence threshold sweeps.

---

## 10) Bottom-Line Scientific Statement

At present, this benchmark run should be treated as an **iteration diagnostic**, not confirmatory evidence.

- It does **not** demonstrate benchmark-level superiority.
- It **does** indicate that the MCP arm has a safer triage profile than vanilla in this setup.
- The next milestone is not “claim victory,” but “produce one clean, locked, fully reproducible rerun with corrected scoring and scope-aware analysis.”

