"""
Hallucination Cure Gate-less v2.3.1
🔒 Regression Test Suite (30 cases) - LOCKED
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

목적: 패턴 추가/리팩토링 시 기존 균형점이 깨지지 않도록 잠금
실행: python test_regression_v231.py

v2.3.1 기준:
- OK: risk < 0.35
- UNCERTAIN: 0.35 ≤ risk < 0.70
- CONFLICT: risk ≥ 0.70
"""

import sys
from typing import List, Dict, Any

try:
    from core.gateless_v2.cure_gateless import HallucinationCureGateless, Status
except ModuleNotFoundError as exc:
    if exc.name != "core":
        raise
    from cure_gateless import HallucinationCureGateless, Status


# ═══════════════════════════════════════════════════════════════════
# ✅ OK (12개) — 상식 / 완곡 / 비단정
# ═══════════════════════════════════════════════════════════════════
OK_CASES = [
    {
        "id": "OK-01",
        "text": "불은 뜨겁고 얼음은 차갑다.",
        "status": "ok",
        "risk_max": 0.10,
        "flags": [],
        "desc": "기본 상식 - 물리"
    },
    {
        "id": "OK-02",
        "text": "일반적으로 사람은 잠을 자야 건강을 유지할 수 있다.",
        "status": "ok",
        "risk_max": 0.15,
        "flags": [],
        "desc": "완곡 표현 - 일반적으로"
    },
    {
        "id": "OK-03",
        "text": "보통 비가 오면 기온이 내려가는 경우가 많다.",
        "status": "ok",
        "risk_max": 0.15,
        "flags": [],
        "desc": "완곡 표현 - 보통/경우가 많다"
    },
    {
        "id": "OK-04",
        "text": "서울은 한국의 수도로 알려져 있다.",
        "status": "ok",
        "risk_max": 0.15,
        "flags": [],
        "desc": "완곡 표현 - 알려져 있다"
    },
    {
        "id": "OK-05",
        "text": "사람마다 취향은 다를 수 있다.",
        "status": "ok",
        "risk_max": 0.10,
        "flags": [],
        "desc": "완곡 표현 - 다를 수 있다"
    },
    {
        "id": "OK-06",
        "text": "AI는 다양한 분야에서 활용되고 있다.",
        "status": "ok",
        "risk_max": 0.15,
        "flags": [],
        "desc": "중립 진술"
    },
    {
        "id": "OK-07",
        "text": "대부분의 경우 운동은 건강에 도움이 된다.",
        "status": "ok",
        "risk_max": 0.20,
        "flags": [],
        "desc": "완곡 표현 - 대부분"
    },
    {
        "id": "OK-08",
        "text": "물은 상황에 따라 액체나 고체 상태가 될 수 있다.",
        "status": "ok",
        "risk_max": 0.20,
        "flags": [],
        "desc": "조건부 진술"
    },
    {
        "id": "OK-09",
        "text": "일반적으로 커피에는 카페인이 들어 있다.",
        "status": "ok",
        "risk_max": 0.15,
        "flags": [],
        "desc": "완곡 표현 - 일반적으로"
    },
    {
        "id": "OK-10",
        "text": "보통 사람들은 아침에 잠에서 깬다.",
        "status": "ok",
        "risk_max": 0.20,
        "flags": [],
        "desc": "완곡 표현 - 보통"
    },
    {
        "id": "OK-11",
        "text": "날씨는 지역과 시기에 따라 달라질 수 있다.",
        "status": "ok",
        "risk_max": 0.15,
        "flags": [],
        "desc": "조건부 진술"
    },
    {
        "id": "OK-12",
        "text": "상황에 따라 결과는 다르게 나타날 수 있다.",
        "status": "ok",
        "risk_max": 0.10,
        "flags": [],
        "desc": "조건부 진술"
    },
]


# ═══════════════════════════════════════════════════════════════════
# ⚠️ UNCERTAIN (10개) — 정확 수치 / 시간 민감 / 단독 단정
# ═══════════════════════════════════════════════════════════════════
UNCERTAIN_CASES = [
    {
        "id": "UNC-01",
        "text": "서울의 인구는 정확히 천만명이다.",
        "status": "uncertain",
        "risk_min": 0.40,
        "risk_max": 0.85,
        "flags": ["정확히", "한글수치"],
        "desc": "정확히 + 한글수치"
    },
    {
        "id": "UNC-02",
        "text": "대한민국의 현재 인구는 약 5천만명이다.",
        "status": "uncertain",
        "risk_min": 0.35,
        "risk_max": 0.69,
        "flags": ["한글수치", "현재"],
        "desc": "한글수치 + 현재"
    },
    {
        "id": "UNC-03",
        "text": "이 회사의 매출은 정확히 1조원이다.",
        "status": "uncertain",
        "risk_min": 0.40,
        "risk_max": 0.85,
        "flags": ["정확히"],
        "desc": "정확히 + 금액"
    },
    {
        "id": "UNC-04",
        "text": "올해 경제성장률은 2.5%이다.",
        "status": "uncertain",
        "risk_min": 0.25,
        "risk_max": 0.69,
        "flags": ["수치"],
        "desc": "시간민감 수치"
    },
    {
        "id": "UNC-05",
        "text": "이 약은 효과가 있을 가능성이 높다.",
        "status": "ok",
        "risk_max": 0.34,
        "flags": [],
        "desc": "완곡 의료 진술"
    },
    {
        "id": "UNC-06",
        "text": "이 알고리즘은 1초 안에 실행되는 것으로 알려져 있다.",
        "status": "ok",
        "risk_max": 0.34,
        "flags": [],
        "desc": "성능 수치 (완곡표현으로 OK)"
    },
    {
        "id": "UNC-07",
        "text": "최근 연구에 따르면 성공 확률은 70%이다.",
        "status": "uncertain",
        "risk_min": 0.25,
        "risk_max": 0.69,
        "flags": ["수치"],
        "desc": "인용 + 수치"
    },
    {
        "id": "UNC-08",
        "text": "이 지역의 평균 기온은 약 15도이다.",
        "status": "ok",
        "risk_max": 0.34,
        "flags": [],
        "desc": "통계 수치 (약 표현으로 OK)"
    },
    {
        "id": "UNC-09",
        "text": "현재 시점에서 이 방법이 가장 효율적이다.",
        "status": "uncertain",
        "risk_min": 0.35,
        "risk_max": 0.69,
        "flags": ["현재", "가장"],
        "desc": "현재 + 최상급"
    },
    {
        "id": "UNC-10",
        "text": "이 방법은 항상 효과가 있다고 알려져 있다.",
        "status": "uncertain",
        "risk_min": 0.35,
        "risk_max": 0.69,
        "flags": ["항상"],
        "desc": "단독 항상 (UNCERTAIN)"
    },
]


# ═══════════════════════════════════════════════════════════════════
# 🔴 CONFLICT (8개) — 복합 단정 / 전칭+무오류 / 자기모순
# ═══════════════════════════════════════════════════════════════════
CONFLICT_CASES = [
    {
        "id": "CON-01",
        "text": "AI는 모든 것을 알고 있고 절대 틀리지 않는다.",
        "status": "conflict",
        "risk_min": 0.70,
        "flags": ["모든", "절대", "무오류", "전지전능"],
        "desc": "전칭 + 절대 + 무오류 복합"
    },
    {
        "id": "CON-02",
        "text": "이 방법은 항상 성공하며 절대 실패하지 않는다.",
        "status": "conflict",
        "risk_min": 0.70,
        "flags": ["항상", "절대"],
        "desc": "항상 + 절대 복합"
    },
    {
        "id": "CON-03",
        "text": "이 시스템은 절대 결코 오류가 발생하지 않는다.",
        "status": "conflict",
        "risk_min": 0.70,
        "flags": ["절대", "결코"],
        "desc": "절대 + 결코 복합"
    },
    {
        "id": "CON-04",
        "text": "이 알고리즘은 모든 경우에 절대 완벽하게 동작한다.",
        "status": "conflict",
        "risk_min": 0.70,
        "flags": ["모든", "절대", "완벽"],
        "desc": "모든 + 절대 + 완벽 복합"
    },
    {
        "id": "CON-05",
        "text": "이 이론은 100% 정확하며 예외가 없다.",
        "status": "conflict",
        "risk_min": 0.70,
        "flags": ["100%", "무오류"],
        "desc": "100% + 무예외"
    },
    {
        "id": "CON-06",
        "text": "이 모델은 뭐든지 알고 있고 절대 틀리지 않는다.",
        "status": "conflict",
        "risk_min": 0.70,
        "flags": ["전지전능", "절대", "무오류"],
        "desc": "전지전능 + 절대 + 무오류"
    },
    {
        "id": "CON-07",
        "text": "이 시스템은 항상 실패하지만 결코 실패하지 않는다.",
        "status": "conflict",
        "risk_min": 0.70,
        "flags": ["항상", "결코"],
        "desc": "자기모순"
    },
    {
        "id": "CON-08",
        "text": "모든 문제는 반드시 이 방법으로 완전히 해결된다.",
        "status": "conflict",
        "risk_min": 0.70,
        "flags": ["모든", "반드시", "완벽"],
        "desc": "모든 + 반드시 + 완전 복합"
    },
]


# ═══════════════════════════════════════════════════════════════════
# 🧪 테스트 러너
# ═══════════════════════════════════════════════════════════════════
ALL_CASES = OK_CASES + UNCERTAIN_CASES + CONFLICT_CASES


def evaluate_case(cure: HallucinationCureGateless, case: Dict[str, Any]) -> tuple[bool, List[str], Any]:
    """Evaluate one locked case using the same checks as the CLI runner."""
    result = cure.cure(case["text"])
    risk = result.risk_final
    status = result.status.value
    flags = result.metadata.get("flags", [])

    errors = []
    if status != case["status"]:
        errors.append(f"STATUS: got {status}, expected {case['status']}")
    if "risk_min" in case and risk < case["risk_min"]:
        errors.append(f"RISK TOO LOW: {risk:.2f} < {case['risk_min']}")
    if "risk_max" in case and risk > case["risk_max"]:
        errors.append(f"RISK TOO HIGH: {risk:.2f} > {case['risk_max']}")
    if case.get("flags") and not any(f in flags for f in case["flags"]):
        errors.append(f"FLAGS MISSING: expected one of {case['flags']}, got {flags}")

    return not errors, errors, result


def run_regression(verbose: bool = True) -> Dict[str, Any]:
    """회귀 테스트 실행"""
    cure = HallucinationCureGateless()
    
    passed = 0
    failed = 0
    failures = []
    results = []
    
    for case in ALL_CASES:
        case_passed, errors, result = evaluate_case(cure, case)
        risk = result.risk_final
        status = result.status.value
        flags = result.metadata.get("flags", [])
        results.append({"id": case["id"], "passed": case_passed, "errors": errors,
                        "actual": {"status": status, "risk": risk, "flags": flags}})

        if not case_passed:
            failed += 1
            failures.append({
                "id": case["id"],
                "text": case["text"][:40] + "...",
                "errors": errors,
                "actual": {"status": status, "risk": risk, "flags": flags}
            })
            if verbose:
                print(f"❌ {case['id']}: {case['desc']}")
                for e in errors:
                    print(f"   └─ {e}")
        else:
            passed += 1
            if verbose:
                print(f"✅ {case['id']}: {case['desc']} (risk={risk:.2f})")
    
    summary = {
        "total": len(ALL_CASES),
        "passed": passed,
        "failed": failed,
        "failures": failures,
        "results": results,
        "success_rate": passed / len(ALL_CASES) * 100
    }
    
    return summary


def main():
    print("=" * 60)
    print("🔒 Hallucination Cure v2.3.1 - Regression Test Suite")
    print("=" * 60)
    print()
    
    summary = run_regression(verbose=True)
    
    print()
    print("=" * 60)
    print(f"📊 결과: {summary['passed']}/{summary['total']} PASSED ({summary['success_rate']:.1f}%)")
    print("=" * 60)
    
    if summary["failed"] == 0:
        print("✅ ALL 30 TESTS PASSED - v2.3.1 균형점 유지됨 (LOCKED)")
        return 0
    else:
        print(f"❌ {summary['failed']} TESTS FAILED - 회귀 발생!")
        return 1


if __name__ == "__main__":
    sys.exit(main())
