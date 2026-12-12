"""
Gate-less v2 Verdict System
- 차단 없음, 상태 출력만
- OK / UNCERTAIN / CONFLICT
"""
from enum import Enum
from dataclasses import dataclass, field
from typing import List, Optional


class Status(Enum):
    """최종 출력 상태 (3단계 고정)"""
    OK = "OK"
    UNCERTAIN = "UNCERTAIN"
    CONFLICT = "CONFLICT"


class ClaimStatus(Enum):
    """클레임 단위 상태"""
    VERIFIED = "VERIFIED"
    ESTIMATED = "ESTIMATED"
    UNKNOWN = "UNKNOWN"


@dataclass
class Claim:
    """개별 클레임"""
    text: str
    status: ClaimStatus
    confidence: float = 1.0
    evidence: Optional[str] = None
    
    def to_dict(self) -> dict:
        return {
            "claim": self.text,
            "status": self.status.value,
            "confidence": self.confidence,
            "evidence": self.evidence
        }


@dataclass
class CureResult:
    """큐어 최종 결과"""
    status: Status
    risk_score: float
    claims: List[Claim] = field(default_factory=list)
    output: str = ""
    metadata: dict = field(default_factory=dict)
    
    @property
    def is_safe(self) -> bool:
        return self.status == Status.OK
    
    @property
    def needs_caution(self) -> bool:
        return self.status in (Status.UNCERTAIN, Status.CONFLICT)
    
    def to_dict(self) -> dict:
        return {
            "status": self.status.value,
            "risk_score": self.risk_score,
            "claims": [c.to_dict() for c in self.claims],
            "output": self.output,
            "metadata": self.metadata
        }


THRESHOLD_OK = 0.35
THRESHOLD_UNCERTAIN = 0.70


def determine_status(risk: float) -> Status:
    if risk < THRESHOLD_OK:
        return Status.OK
    elif risk < THRESHOLD_UNCERTAIN:
        return Status.UNCERTAIN
    else:
        return Status.CONFLICT
