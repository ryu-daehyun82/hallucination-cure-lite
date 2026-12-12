"""
Gate-less Hallucination Cure v2 - 메인 통합 엔진
"""
from typing import Optional, Dict, Any, Callable
from .verdict import Status, Claim, ClaimStatus, CureResult, determine_status
from .claim_splitter import ClaimSplitter
from .risk_ensemble import RiskEnsemble
from .tone_converter import ToneConverter
from .assertion_blocker import AssertionBlocker
from .output_formatter import OutputFormatter


class HallucinationCureGateless:
    """Gate-less 할루시네이션 큐어 v2"""
    
    def __init__(self, opensource_scorer: Optional[Callable[[str], float]] = None):
        self.splitter = ClaimSplitter()
        self.ensemble = RiskEnsemble()
        self.converter = ToneConverter()
        self.blocker = AssertionBlocker()
        self.formatter = OutputFormatter()
        self.opensource_scorer = opensource_scorer
    
    def cure(self, text: str) -> CureResult:
        claims = self.splitter.analyze(text)
        r_ours = self.splitter.get_risk_score(claims)
        
        r_open = 0.0
        if self.opensource_scorer:
            try:
                r_open = self.opensource_scorer(text)
            except Exception:
                r_open = 0.0
        
        risk_final = self.ensemble.ensemble(r_ours, r_open)
        status = determine_status(risk_final)
        converted_text = self.converter.convert(text, risk_final)
        blocked_text, blocked_list = self.blocker.block(converted_text, risk_final)
        
        return CureResult(
            status=status,
            risk_score=risk_final,
            claims=claims,
            output=blocked_text,
            metadata={
                "r_ours": r_ours,
                "r_open": r_open,
                "dominant_source": self.ensemble.get_dominant_source(),
                "blocked_count": len(blocked_list),
                "original_text": text
            }
        )
    
    def cure_with_format(self, text: str, include_markers: bool = True) -> str:
        result = self.cure(text)
        return self.formatter.format(result, include_markers)
    
    def cure_json(self, text: str) -> dict:
        result = self.cure(text)
        return self.formatter.format_json_friendly(result)
    
    def set_opensource_scorer(self, scorer: Callable[[str], float]):
        self.opensource_scorer = scorer


def cure(text: str) -> CureResult:
    engine = HallucinationCureGateless()
    return engine.cure(text)


def cure_formatted(text: str) -> str:
    engine = HallucinationCureGateless()
    return engine.cure_with_format(text)


EFFECT_SUMMARY = """
Gate-less Hallucination Cure v2
===============================
핵심 원칙:
- 차단 없음 (게이트 제거)
- 상태 출력: OK / UNCERTAIN / CONFLICT
- 리스크 합성: max(우리, 오픈소스)
- 단정 금지 룰 적용

상태 기준:
- risk < 0.35       -> OK (단정 가능)
- 0.35 <= risk < 0.7 -> UNCERTAIN (일부 불확실)
- risk >= 0.7       -> CONFLICT (충돌/근거 부족)

본질: 할루시네이션을 막지 않는다.
      거짓이 단정으로 나오지 못하게 만든다.
"""

if __name__ == "__main__":
    print(EFFECT_SUMMARY)
    
    engine = HallucinationCureGateless()
    
    tests = [
        "서울은 한국의 수도이다.",
        "이 약은 반드시 암을 치료한다.",
        "2024년 1월 15일에 정확히 1000명이 참석했다.",
    ]
    
    NL = chr(10)
    print(f"{NL}테스트:")
    for text in tests:
        result = engine.cure(text)
        print(f"{NL}입력: {text}")
        print(f"상태: {result.status.value}")
        print(f"리스크: {result.risk_score:.2f}")
        print(f"출력:{NL}{engine.formatter.format(result)}")
