"""
Gate-less Hallucination Cure v2 - Commercial Modules

설계 원칙:
1. 차단/중단/무응답 없음
2. 항상 답변은 하되, 형태를 바꾼다
3. 불확실성은 숨기지 않고 구조화한다
4. 단정은 증거가 있을 때만 허용
"""
from .verdict import (
    Status, 
    ClaimStatus, 
    Claim, 
    CureResult,
    determine_status,
    THRESHOLD_OK,
    THRESHOLD_UNCERTAIN
)
from .claim_splitter import ClaimSplitter
from .risk_ensemble import RiskEnsemble, RiskSignal
from .tone_converter import ToneConverter
from .assertion_blocker import AssertionBlocker, BlockedAssertion
from .output_formatter import OutputFormatter
from .cure_gateless import (
    HallucinationCureGateless,
    cure,
    cure_formatted,
    EFFECT_SUMMARY
)

__all__ = [
    # 상태/결과
    "Status",
    "ClaimStatus", 
    "Claim",
    "CureResult",
    "determine_status",
    "THRESHOLD_OK",
    "THRESHOLD_UNCERTAIN",
    
    # 구성요소
    "ClaimSplitter",
    "RiskEnsemble",
    "RiskSignal",
    "ToneConverter",
    "AssertionBlocker",
    "BlockedAssertion",
    "OutputFormatter",
    
    # 메인 엔진
    "HallucinationCureGateless",
    "cure",
    "cure_formatted",
    "EFFECT_SUMMARY",
]

__version__ = "2.0.0"
__codename__ = "Gate-less"
