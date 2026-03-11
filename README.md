# Silent Law — § 309 BGB Statutory Compliance Checker

An MCP server that checks German AGB (Allgemeine Geschäftsbedingungen / general terms and conditions) clauses against all 16 mandatory prohibitions in § 309 BGB. Determines voidness (Nichtigkeit) and identifies what the law substitutes in place of each void clause.

**Proof of concept** for a doctoral research framework addressing the "silent law problem" — the gap between what contracts say and what mandatory statutory law does to those contracts.

## The Problem

Current legal AI tools (Harvey, Luminance, Beck-Noxtua, Claude Legal Plugin) operate at **Layer 1**: they check contracts against playbooks, find relevant law, draft and review. None systematically check whether clauses violate mandatory provisions, determine voidness, and map substitution rules.

A clause that gets GREEN from playbook review can still be **VOID under § 309 BGB** — because the organization's standard terms themselves violate mandatory law.

## Architecture

Three concentric rings. The inner ring never imports from the middle ring.

```
┌─────────────────────────────────────────────────┐
│  Outer Ring: Claude Skill (Phase 2)             │
│  skill/bgb-compliance/                          │
├─────────────────────────────────────────────────┤
│  Middle Ring: Deployment Wrappers               │
│  wrappers/mcp_server.py  (~50 lines plumbing)   │
├─────────────────────────────────────────────────┤
│  Inner Ring: Model-Agnostic Python Core         │
│  silent_law/                                    │
│  ├── validation/ (models, validators, checker)  │
│  ├── knowledge/  (prohibitions.json, subs.json) │
│  ├── extraction/ (LLM prompt templates)         │
│  └── reporting/  (output formatting)            │
└─────────────────────────────────────────────────┘
```

**Three validation layers:**

| Layer | Role | Technology | Trust Level |
|-------|------|-----------|-------------|
| A | Extract structured data from clauses | Any LLM (Claude, GPT-4, etc.) | Untrusted |
| B | Legal knowledge base | JSON (§ 309 prohibitions + substitutions) | Verified |
| C | Deterministic compliance checks | Python if/else logic | Trusted |

**Key principle:** The LLM extracts, the rules decide. The LLM never determines whether a clause is void.

## Quick Start

```bash
# Install dependencies
uv sync --dev

# Run tests (86 tests covering all 16 prohibitions)
uv run pytest tests/ -v

# Start MCP server (stdio mode — for Claude Desktop, Claude Code, Cursor)
uv run wrappers/mcp_server.py

# Start MCP server (HTTP mode — for browser/inspector)
uv run wrappers/mcp_server.py --http
```

## MCP Client Configuration

Add to your MCP client config (Claude Desktop, Claude Code, Cursor, etc.):

```json
{
  "mcpServers": {
    "silent-law": {
      "command": "uv",
      "args": ["--directory", "/path/to/silent-law-mcp", "run", "wrappers/mcp_server.py"]
    }
  }
}
```

## MCP Tools

| Tool | Purpose |
|------|---------|
| `check_clause` | Check a single AGB clause against relevant § 309 prohibitions |
| `check_contract` | Extract and check all clauses in a contract (two-phase) |
| `explain_prohibition` | Return full detail on a specific § 309 Nr. X prohibition |
| `get_substitution_rule` | What the law substitutes for a void clause |

## The 16 Prohibitions

| § 309 Nr. | Topic (DE) | Topic (EN) | Key Threshold |
|-----------|-----------|-----------|---------------|
| 1 | Kurzfristige Preiserhöhungen | Short-term price increases | 4 months |
| 2 | Nachfrist | Extension of time | Context-dependent |
| 3 | Aufrechnungsverbot | Set-off prohibition | Undisputed claims |
| 4 | Mahnung, Fristsetzung | Warning/deadlines | Statutory requirement |
| 5 | Pauschalierter Schadensersatz | Lump-sum damages | Typical expected damage |
| 6 | Vertragsstrafe | Contractual penalty | Acceptance/payment |
| 7 | Haftungsausschluss | Liability exclusion | Personal injury, gross fault |
| 8a | Mängelrechte (Kauf) | Defect rights (sales) | 24 months (B2C new) |
| 8b | Mängelrechte (Werk) | Defect rights (works) | 12 months minimum |
| 9 | Laufzeit | Contract duration | 2yr/1yr/3mo |
| 10 | Vertragspartnerwechsel | Party substitution | Withdrawal right |
| 11 | Vertreterhaftung | Agent liability | Statutory limits |
| 12 | Beweislast | Burden of proof | User's sphere |
| 13 | Formerfordernisse | Form requirements | Schriftform maximum |
| 14 | Zugangsfiktion | Deemed receipt | Actual receipt |
| 15 | Abtretungsausschluss | Assignment exclusion | Monetary claims |
| 16 | Zurückbehaltung | Retention rights | § 273 BGB |

## Regime Toggle (B2C / B2B / Individual)

All MCP tools accept a `regime` parameter:

| Regime | Behavior |
|--------|----------|
| `B2C_AGB` (default) | § 309 violations → **VOID** with substitution rules |
| `B2B` | Same matches → **INDICATIVE_VIOLATION** (Indizwirkung under § 310 Abs. 1 BGB) |
| `individual` | § 309 does not apply — skip validation entirely |

## Extraction Requirements

- **temperature=0** is mandatory for all LLM extraction calls. Without this, the same clause can produce different verdicts across runs, undermining the deterministic validation claim.
- **Confidence scoring**: All extraction prompts request a confidence score (0.0–1.0). Below 0.75 (uncalibrated threshold) → automatic NEEDS_REVIEW.
- **"Soweit gesetzlich zulässig"**: This savings clause does NOT cure a § 309 violation. Extraction prompts instruct the LLM to extract actual values regardless.

## Example: Detecting a Warranty Violation

```python
from silent_law.validation.models import WarrantyClauseData, ContractType, GoodsCondition
from silent_law.validation.validators import check_309_nr_8a

# A 6-month warranty in a B2C sales contract
data = WarrantyClauseData(
    contract_type=ContractType.KAUFVERTRAG,
    is_b2c=True,
    goods_condition=GoodsCondition.NEW,
    limitation_period_months=6.0,
)

results = check_309_nr_8a(data, "Mängelansprüche verjähren in 6 Monaten.")

for r in results:
    if r.status.value == "VOID":
        print(f"VOID: {r.paragraph}")
        print(f"Reason: {r.reason_en}")
        print(f"Substitution: {r.substitution_rule}")
        # VOID: § 309 Nr. 8a BGB
        # Reason: Warranty period of 6.0 months below minimum 24.0 months
        # Substitution: § 438 Abs. 1 Nr. 3 BGB (24-month period applies)
```

## Known Limitations

- **§ 309 scope only**: Clauses violating § 305c, § 307, or § 308 are routed to NEEDS_REVIEW, not validated.
- **Confidence threshold uncalibrated**: The 0.75 threshold is provisional. Proper calibration requires 50+ annotated clauses.
- **Extraction is near-deterministic**: Even at temperature=0, LLM providers may vary outputs slightly across versions.
- **No institutional knowledge layer**: Only statutory knowledge is encoded. Enterprise-specific risk appetites and templates are future work.

## Project Structure

```
silent-law-mcp/
├── silent_law/                 # Inner ring: model-agnostic Python core
│   ├── __init__.py
│   ├── validation/
│   │   ├── models.py           # Pydantic schemas (boundary enforcement)
│   │   ├── validators.py       # 16 deterministic prohibition checkers
│   │   └── checker.py          # Orchestration layer
│   ├── knowledge/
│   │   ├── prohibitions.json   # All 16 § 309 prohibitions
│   │   └── substitutions.json  # Statutory substitution rules
│   ├── extraction/
│   │   └── prompts.py          # LLM extraction prompt templates
│   └── reporting/
│       └── formatter.py        # Output formatting (JSON + text)
├── wrappers/                   # Middle ring: deployment wrappers
│   └── mcp_server.py           # FastMCP server (Phase 1)
├── skill/                      # Outer ring: Claude plugin (Phase 2)
│   └── bgb-compliance/
├── tests/
│   ├── test_validation.py      # 86 unit tests
│   └── contracts/              # 6 synthetic German AGB contracts
├── pyproject.toml
├── LICENSE                     # Apache 2.0
├── SECURITY.md                 # Trust architecture documentation
└── README.md
```

## Security

See [SECURITY.md](SECURITY.md) for the full trust architecture.

The LLM extraction layer is treated as **untrusted input**. All LLM output passes through Pydantic schema validation before reaching deterministic validators. The validator cannot return VALID because the LLM said so — only because the deterministic check passed.

## License

Apache 2.0. See [LICENSE](LICENSE).

## Author

Jasper Michieka — Kenyan-trained advocate (2019), German LL.M. in Digitalization and Law (Universitat Wurzburg, 2023-2025).

## Disclaimer

This tool is for informational and research purposes only. It does not constitute legal advice. Always consult a qualified German lawyer for legal compliance matters.
