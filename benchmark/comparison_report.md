## AGB-DE A/B Comparison Report

### Data
- Ground-truth clauses: **3759**
- Dataset: `d4br4/agb-de`

### Prompt A — Silent Law MCP
- TP: **4**
- FP: **44**
- FN: **41**
- TN: **575**
- Deferred: **3095**
- Precision: **0.083**
- Recall: **0.089**
- F1: **0.086**
- Dangerous Miss Rate: **0.236**

### Prompt B — Vanilla
- TP: **3**
- FP: **39**
- FN: **171**
- TN: **3546**
- Deferred: **0**
- Precision: **0.071**
- Recall: **0.017**
- F1: **0.028**
- Dangerous Miss Rate: **0.983**

### Published Baselines (Braun & Matthes, ACL 2024)
- Best published: **P=0.51 / R=0.57 / F1=0.54**
- GPT-3.5: **P=0.06 / R=0.92 / F1=0.11**

### Quick Comparison
- Silent Law F1: **0.086**
- Vanilla F1: **0.028**
- Silent Law beats baseline (0.54): **NO**
- Vanilla beats baseline (0.54): **NO**
