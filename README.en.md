# Hallucination Cure Lite

[![CI](https://github.com/ryu-daehyun82/hallucination-cure-lite/actions/workflows/ci.yml/badge.svg)](https://github.com/ryu-daehyun82/hallucination-cure-lite/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11+-blue.svg)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[한국어](README.md) | **English**

A lightweight **bilingual Korean/English hallucination mitigation, assertion blocker, and uncertainty normalizer**.
Without calling external paid LLM APIs, it detects overconfident assertions and factual conflict risks using deterministic rules and normalized knowledge-base (KB) matching, then rewrites claims into qualified wording.

## Comparison with `hallucination-cure`

| Aspect | `hallucination-cure-lite` (this repo) | [`hallucination-cure`](https://github.com/ryu-daehyun82/hallucination-cure) |
|---|---|---|
| Goal | Gate-less mitigation: keep responding while softening risky assertions | Evidence-bound three-valued verification (`TRUE` / `FALSE` / `UNKNOWN`) |
| Mechanism | Rule-based risk ensemble + KB normalizer/matcher + idempotent tone rewrite | Exact structure-key verifier + optional guarded LLM judge |
| Runtime deps | Standard library only for core engine | Standard library only for core engine (optional `OpenAICompatClient`) |

## Pipeline

```mermaid
flowchart LR
    Input[LLM Draft Text] --> Cap["Length Cap (4000 chars)"]
    Cap --> Splitter[ClaimSplitter]
    Splitter --> Ensemble["RiskEnsemble (26 KO/EN pattern rules)"]
    Ensemble --> Blocker[AssertionBlocker / ToneConverter]
    Blocker --> Verdict{risk_final}
    Verdict -->|"risk < 0.35"| OK[OK]
    Verdict -->|"0.35 <= risk < 0.70"| UNC["UNCERTAIN (rewritten + notice)"]
    Verdict -->|"risk >= 0.70"| CONF["CONFLICT (rewritten + verification warning)"]
```

## Quick Start

```python
from core.gateless_v2.cure_gateless import HallucinationCureGateless
from core.matcher import KBMatcher

cure = HallucinationCureGateless()
result = cure.cure("서울은 한국의 수도이며, 인구는 정확히 천만명이다.")

print(result.status.value)           # "uncertain"
print(round(result.risk_final, 2))   # 0.65
print(result.rewritten)              # softened wording + source check note

matcher = KBMatcher("kb")
print(len(matcher.all_positives))    # positive facts loaded from kb/*.json
```

## Components

- **`core/normalizer.py` & `core/matcher.py`**: Korean ending/stem and English text normalization (`KoreanNormalizer`, `EnglishNormalizer`) with positive/negative matching over `kb/` (`KBMatcher`).
- **`core/gateless_v2/` ([v2.3.1 Locked](core/gateless_v2/LOCK_v231.md))**:
  - `claim_splitter.py`: sentence and conjunction claim splitting
  - `risk_ensemble.py`: pattern-based risk scoring (`OK < 0.35`, `UNCERTAIN < 0.70`, `CONFLICT >= 0.70`)
  - `assertion_blocker.py` / `tone_converter.py`: numeric/citation assertion detection and idempotent tone softening
  - `verdict.py` / `cure_gateless.py`: `Status`, `ClaimStatus`, `CureResult`, and `HallucinationCureGateless` pipeline
- **`kb/`**: JSON knowledge base (`common_hallucinations.json`, `science_facts.json`).
- *(Optional)* `benchmark_hallucination.py` and `hallucination_stress_test.py` require `requests` and a local Ollama server.

## Installation and Tests

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python core/gateless_v2/test_regression_v231.py
```

### Verification Record
- `tests/test_v231_suite.py`: verifies `KBMatcher`, normalizers, and the locked **30/30 v2.3.1 regression suite** (`OK` / `UNCERTAIN` / `CONFLICT` bounds; tested on GitHub Actions CI for Python 3.11 and 3.12).
- Qualitative local LLM test notes: [`TEST_REPORT_20260106.md`](TEST_REPORT_20260106.md).
- Limitations: deterministic rule and KB matching does not perform semantic entailment or live external retrieval.

## Related Projects

| Repository | Role |
|---|---|
| [`hallucination-cure`](https://github.com/ryu-daehyun82/hallucination-cure) | Evidence-bound three-valued (`TRUE` / `FALSE` / `UNKNOWN`) claim verification gate |
| [`llm-safety-guard`](https://github.com/ryu-daehyun82/llm-safety-guard) | Multi-layer LLM safety guards, constitution policy engine, WriteGate and Context Trust Gate |
| [`aica-orchestrator`](https://github.com/ryu-daehyun82/aica-orchestrator) | Signed-permit, budget-bounded AI execution governance and hybrid routing kernel |

## License
[MIT License](LICENSE)
