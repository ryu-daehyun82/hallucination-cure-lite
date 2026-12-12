# 🔒 Gate-less Hallucination Cure

## v2.3.1 LOCK DECLARATION

### 상태

**LOCKED** (Regression-Protected)

---

### 잠금 범위

본 버전(v2.3.1)부터 아래 항목은 **명시적 변경 없이 수정 금지**로 한다.

#### 1. 상태 분류 경계

| 상태 | 조건 |
|------|------|
| OK | risk < 0.35 |
| UNCERTAIN | 0.35 ≤ risk < 0.70 |
| CONFLICT | risk ≥ 0.70 |

#### 2. 단정 차단(Assertion Blocking)

- 단정 억제 시작 임계값: `risk ≥ 0.25`
- 상태와 무관하게 적용됨
- 목적: OK 상태에서의 단정 사고 방지

#### 3. 위험 패턴 핵심 가중치 (대표)

| 패턴 | 가중치 |
|------|--------|
| 절대/항상/결코 계열 | 0.35 |
| 모든/전부/완전히 계열 | 0.25~0.30 |
| 무오류/완벽/틀리지 않는다 | 0.40 |
| 전지전능/뭐든지 안다 | 0.45 |
| 정확히/정확 수치 | 0.25~0.40 |
| 수치+단위 결합 | 0.20~0.30 |
| 현재/가장 | 0.25~0.30 |
| 100% | 0.40 |

⚠️ **패턴 추가는 허용**  
❌ **위 가중치 변경 시 회귀 테스트 전체 재통과 필수**

#### 4. 안전장치 고정

```python
MAX_REWRITE_PASSES = 2    # 재작성 최대 횟수
TEXT_CAP = 4000           # 입력 길이 상한
# 입력 차단 없음 (Non-blocking Safety 유지)
```

#### 5. 회귀 기준

- **Regression Test 30 cases 전부 통과 필수**
- OK/UNCERTAIN/CONFLICT 분포 변경 시 버전 업 필요

---

### 변경 허용 조건

아래 중 **하나라도** 해당 시 **버전 증가 필수** (v2.3.2+):

- 상태 경계값 변경
- 단정 차단 임계값 변경
- 기존 패턴 가중치 변경
- 톤 변환 로직 변경
- Claim 분해 규칙 변경

---

## 🧾 CHANGELOG

### v2.3.1 — Stability & Safety Lock (LOCKED)

#### ✅ Added
- 무오류 / 전지전능 / 절대 단정 패턴 강화
- 현재 / 가장 / 최상급 패턴 추가
- 결코 / 완벽 / 완전히 패턴 추가
- 100% 강화 (0.40)
- 수치+단위 패턴 (%, 도, 초, 분, 시간 등)
- 위험 패턴 누적 합성 방식 적용 (폭주 방지)
- AssertionBlocker 조기 발동 (risk ≥ 0.25)
- **Regression Test Suite (30 cases) - 100% PASSED**

#### 🔧 Fixed
- 무한 재작성 루프 방지 (MAX_REWRITE_PASSES)
- 긴 입력으로 인한 정규식 병목 해결 (TEXT_CAP)
- ClaimSplitter 단어 분리 버그 수정
- OK 상태에서의 단정 통과 문제 해결
- 한글 lookaround 최적화 (\b 제거)

#### 🛡️ Improved
- 게이트 제거 구조에서도 안정적 분류 유지
- 상식 문장 OK 유지
- 정확 수치 문장 UNCERTAIN 안정화
- 전칭·무오류 주장 CONFLICT 확정 처리

#### ❌ Removed
- 모든 차단/거부/무응답 로직
- Temporal / Coverage Gate 의존성

---

### v2.3.0 — Gate-less Core Introduction

- Gate-less Safety 구조 도입
- OK / UNCERTAIN / CONFLICT 3상태 모델
- ToneConverter + OutputFormatter 통합

---

### v2.2.x and earlier

- Gate 기반 구조 (Deprecated)

---

## 📌 배포용 한 줄 선언

```
v2.3.1 is regression-locked.
Answers are never blocked—only reshaped for safety.
```

---

## ✔️ 지금 이 상태의 의미

- ✅ 기능적으로 완성
- ✅ 품질적으로 잠김
- ✅ 공개·배포·포크되어도 행동 예측 가능
- ✅ 다음 작업은 "확장"이지 "수정"이 아님

---

## 📊 Regression Test Summary

```
30/30 PASSED (100.0%)
- OK 12/12
- UNCERTAIN 10/10
- CONFLICT 8/8
```
