## Clean Test-Split A/B Report

### Data
- Split: **test only**
- Clauses: **755**

### Prompt A (MCP)
- TP: **2** FP: **10** FN: **10** TN: **158** Deferred: **575**
- Precision: **0.167** Recall: **0.167** F1: **0.167**
- Dangerous Miss Rate: **0.27**

### Prompt B (Vanilla, no MCP)
- TP: **3** FP: **11** FN: **34** TN: **707** Deferred: **0**
- Precision: **0.214** Recall: **0.081** F1: **0.118**
- Dangerous Miss Rate: **0.919**

### Baselines
- Best published: **P=0.51 / R=0.57 / F1=0.54**
- GPT-3.5: **P=0.06 / R=0.92 / F1=0.11**
