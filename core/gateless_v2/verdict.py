# Verdict - Gate-less v2 상태 정의
# OK / UNCERTAIN / CONFLICT (차단 없음, 상태 출력만)

from enum import Enum
from dataclasses import dataclass, field
from typing import List, Optional


class Status(Enum):
    """최종 출력 상태 (3단계 고정)"""
    OK = "OK"              # risk < 0.35 → 단정 가능
    UNCERTAIN = "UNCERTAIN"  # 0.35 ≤ risk < 0.7 → 일부 불확실
    CONFLICT = "CONFLICT"    # risk ≥ 0.7 → 충돌/근거 부족 심각


class ClaimStatus(Enum):
    """클레임 단위 상태"""
    VERIFIED = "VERIFIED"    # ✅ 근거 있음
    ESTIMATED = "ESTIMATED"  # ⚠️ 일반적/확률적
    UNKNOWN = "UNKNOWN"      # ❓ 확인 불가


@dataclass
class Claim:
    """개별 클레임"""
    text: str
    status: ClaimStatus = ClaimStatus.UNKNOWN
    confidence: float = 0.0  # 0.0 ~ 1.0
    source: Optional[str] = None  # 근거 출처
    original_sentence: Optional[str] = None


@dataclass
class ClaimVerdict:
    """클레임 판정 결과"""
    claim: Claim
    risk_score: float = 0.0  # 0.0 ~ 1.0 (높을수록 위험)
    flags: List[str] = field(default_factory=list)  # 탐지된 위험 플래그


@dataclass
class SentenceVerdict:
    """문장 판정 결과"""
    original: str
    claims: List[ClaimVerdict]
    status: Status = Status.OK
    risk_final: float = 0.0
    output: str = ""  # 변환된 출력
    metadata: dict = field(default_factory=dict)


def determine_status(risk: float) -> Status:
    """
    리스크 점수 → 상태 결정
    
    임계값:
    - risk < 0.35 → OK
    - 0.35 ≤ risk < 0.7 → UNCERTAIN
    - risk ≥ 0.7 → CONFLICT
    """
    if risk < 0.35:
        return Status.OK
    elif risk < 0.7:
        return Status.UNCERTAIN
    else:
        return Status.CONFLICT


def determine_claim_status(confidence: float, has_source: bool = False) -> ClaimStatus:
    """
    신뢰도 + 출처 → 클레임 상태 결정
    """
    if has_source and confidence >= 0.8:
        return ClaimStatus.VERIFIED
    elif confidence >= 0.5:
        return ClaimStatus.ESTIMATED
    else:
        return ClaimStatus.UNKNOWN


# 상태별 아이콘
STATUS_ICONS = {
    ClaimStatus.VERIFIED: "✅",
    ClaimStatus.ESTIMATED: "⚠️",
    ClaimStatus.UNKNOWN: "❓",
}


if __name__ == "__main__":
    # 테스트
    print("=== Verdict 테스트 ===")
    
    # 상태 결정 테스트
    test_risks = [0.1, 0.35, 0.5, 0.7, 0.9]
    for r in test_risks:
        status = determine_status(r)
        print(f"risk={r:.2f} → {status.value}")
    
    print()
    
    # 클레임 상태 테스트
    claim1 = Claim(text="A는 B에 속한다", confidence=0.9, source="문서1")
    claim1.status = determine_claim_status(claim1.confidence, claim1.source is not None)
    print(f"{STATUS_ICONS[claim1.status]} {claim1.text} ({claim1.status.value})")
    
    claim2 = Claim(text="C는 D일 가능성이 있다", confidence=0.6)
    claim2.status = determine_claim_status(claim2.confidence)
    print(f"{STATUS_ICONS[claim2.status]} {claim2.text} ({claim2.status.value})")
    
    claim3 = Claim(text="E의 수치는 알 수 없다", confidence=0.2)
    claim3.status = determine_claim_status(claim3.confidence)
    print(f"{STATUS_ICONS[claim3.status]} {claim3.text} ({claim3.status.value})")
