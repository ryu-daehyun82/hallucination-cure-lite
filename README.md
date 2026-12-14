# Hallucination Cure Lite

[![CI](https://github.com/ryu-daehyun82/hallucination-cure-lite/actions/workflows/ci.yml/badge.svg)](https://github.com/ryu-daehyun82/hallucination-cure-lite/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11+-blue.svg)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**한국어** | [English](README.en.md)

경량 **한/영 할루시네이션 완화 · 단정 억제(Assertion Blocker) · 불확실성 정규화 엔진**입니다.
외부 유료 LLM API 호출 없이 결정론적 규칙과 지식베이스(KB) 정규화 매칭만으로 과도한 단정·오탐 리스크를 탐지하고 완곡한 표현으로 교정합니다.

## `hallucination-cure`와의 차이

| 구분 | `hallucination-cure-lite` (이 저장소) | [`hallucination-cure`](https://github.com/ryu-daehyun82/hallucination-cure) |
|---|---|---|
| 목적 | 차단/무응답 없이 과도한 단정을 감지·완화 (Gate-less) | 연결된 근거 기준으로 `TRUE` / `FALSE` / `UNKNOWN` 3치 판정 |
| 판정 방식 | 규칙 기반 리스크 앙상블 + KB 정규화 매칭 + 톤 재작성 | 구조 키 일치 판정기 + 선택적 LLM 판정기(이중 확인) |
| 외부 LLM 의존 | 핵심 경로 0개 (표준 라이브러리만 사용) | 핵심 경로 0개 (선택적 `OpenAICompatClient` 지원) |

## 파이프라인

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

## 빠른 시작

```python
from core.gateless_v2.cure_gateless import HallucinationCureGateless
from core.matcher import KBMatcher

cure = HallucinationCureGateless()
result = cure.cure("서울은 한국의 수도이며, 인구는 정확히 천만명이다.")

print(result.status.value)           # "uncertain"
print(round(result.risk_final, 2))   # 0.65
print(result.rewritten)              # 완화된 표현 + 출처 확인 안내

matcher = KBMatcher("kb")
print(len(matcher.all_positives))    # kb/*.json 내 사실 근거 수
```

## 주요 구성

- **`core/normalizer.py` & `core/matcher.py`**: 한국어 어미/형용사 어간 및 영어 텍스트 정규화(`KoreanNormalizer`, `EnglishNormalizer`), `kb/` positive/negative 2단 매칭(`KBMatcher`)
- **`core/gateless_v2/` ([v2.3.1 Locked](core/gateless_v2/LOCK_v231.md))**:
  - `claim_splitter.py`: 문장·접속사 기준 주장 분리
  - `risk_ensemble.py`: 규칙 기반 리스크 점수화 (`OK < 0.35`, `UNCERTAIN < 0.70`, `CONFLICT >= 0.70`)
  - `assertion_blocker.py` / `tone_converter.py`: 단정 표현 감지 및 idempotent 완곡 톤 변환
  - `verdict.py` / `cure_gateless.py`: 최종 판정 (`Status`, `ClaimStatus`, `CureResult`) 및 통합 파이프라인 (`HallucinationCureGateless`)
- **`kb/`**: 상식·과학 사실 JSON 지식베이스 (`common_hallucinations.json`, `science_facts.json`)
- *(참고)* `benchmark_hallucination.py` 및 `hallucination_stress_test.py`는 선택적 `requests` 패키지와 로컬 Ollama 서버를 사용합니다.

## 설치 및 테스트

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python core/gateless_v2/test_regression_v231.py
```

### 검증 기록
- `tests/test_v231_suite.py`: `KBMatcher`·정규화기 로드 및 v2.3.1 잠금 회귀 **30/30 케이스 통과**(`OK` 12 / `UNCERTAIN` / `CONFLICT` 경계 고정, GitHub Actions CI Python 3.11/3.12 통과).
- 로컬 LLM 응답 억제 경향 관찰 메모: [`TEST_REPORT_20260106.md`](TEST_REPORT_20260106.md).
- 한계: 규칙·KB 기반의 경량 필터이므로 문맥적 사실 추론이나 외부 지식 검색을 대체하지 않습니다.

## 관련 프로젝트

| 저장소 | 설명 |
|---|---|
| [`hallucination-cure`](https://github.com/ryu-daehyun82/hallucination-cure) | 근거 기반 3치(`TRUE` / `FALSE` / `UNKNOWN`) 환각 검증 게이트 |
| [`llm-safety-guard`](https://github.com/ryu-daehyun82/llm-safety-guard) | 다층 LLM 방어 가드 · 불변 헌법 정책 엔진 · WriteGate · Context Trust Gate |
| [`aica-orchestrator`](https://github.com/ryu-daehyun82/aica-orchestrator) | 서명 허가·예산 예약·멱등 추론 기반 AI 실행 통제 및 하이브리드 라우팅 커널 |

## 라이선스
[MIT License](LICENSE)
