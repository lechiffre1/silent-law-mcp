## Final Benchmark Report

### Scope
- Dataset: `d4br4/agb-de`
- Split: `test`
- Clauses scored: **755**

### Prompt A (Silent Law MCP) Metrics
- tp: **1**
- fp: **8**
- fn: **10**
- tn: **172**
- deferred: **564**
- precision: **0.111**
- recall: **0.091**
- f1: **0.1**
- dangerous_miss_rate: **0.27**

### Prompt B (Vanilla, same model, no tools) Metrics
- tp: **0**
- fp: **0**
- fn: **37**
- tn: **718**
- deferred: **0**
- precision: **0.0**
- recall: **0.0**
- f1: **0.0**
- dangerous_miss_rate: **1.0**

### Baseline Reference
- Best published baseline: **P=0.51 / R=0.57 / F1=0.54**
- GPT-3.5 baseline: **P=0.06 / R=0.92 / F1=0.11**

### Error Summary
- MCP dangerous misses (VALID on void): **10**
- MCP over-triggers (VOID on valid): **8**
- Vanilla dangerous misses (VALID on void): **37**
- Vanilla over-triggers (VOID on valid): **0**

### Artifacts
- Metrics JSON: `benchmark\comparison_metrics_from_batches.json`
- Error analysis: `benchmark\error_analysis.md`
- Merged MCP outputs: `benchmark\results_mcp\test_run_mcp_from_batches.json`
- Merged vanilla outputs: `benchmark\results_vanilla\test_run_vanilla_from_batches.json`
- Dataset export folder: `benchmark\dataset\local_export`

### Dataset Format Recommendation
- Primary: `Parquet` (compact, typed, fastest for analytics)
- Secondary: `JSONL` (easy line-by-line inspection and interoperability)
- Reproducibility: Hugging Face `save_to_disk` snapshot
