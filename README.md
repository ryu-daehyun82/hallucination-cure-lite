# Hallucination Cure Lite

경량 **한/영 할루시네이션 완화 · 단정 억제(Assertion Blocker) · 불확실성 정규화 엔진**입니다.
외부 유료 LLM API 호출 없이 결정론적 규칙과 지식베이스(KB) 정규화 매칭만으로 과도한 단정·오탐 리스크를 탐지하고 완곡한 표현으로 교정합니다.

## 주요 구성
- **`core/normalizer.py` & `core/matcher.py`**: 한국어 어미/형용사 어간 및 영어 텍스트 정규화, `kb/` positive/negative 2단 매칭(`KBMatcher`)
- **`core/gateless_v2/` (v2.3.1 Locked)**:
  - `claim_splitter.py`: 문장별 주장 분리
  - `risk_ensemble.py`: 규칙 기반 리스크 점수화 (`OK < 0.35`, `UNCERTAIN < 0.70`, `CONFLICT >= 0.70`)
  - `assertion_blocker.py` / `tone_converter.py`: 과도한 단정 차단 및 완곡 톤 변환
  - `verdict.py` / `cure_gateless.py`: 최종 판정 (`Status`) 및 통합 파이프라인 (`HallucinationCureGateless`)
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

## 라이선스
[MIT License](LICENSE)
