# Risk Ensemble - CURE-lite v2.4 Enhanced
# 우리 큐어 + 오픈소스 큐어 합성 + 언어적 위험 신호 탐지
# Gate-less v2: 게이트 없으므로 합의가 안전장치

from dataclasses import dataclass, field
from typing import List, Optional, Callable, Dict, Set, Tuple
from enum import Enum
import re

from .verdict import Status, determine_status


# ============================================================
# HIGH STAKES 도메인 키워드
# ============================================================

HIGH_STAKES_KEYWORDS: Dict[str, Set[str]] = {
    "medical": {
        "약", "부작용", "치료", "완치", "병", "증상", "의사", "수술", 
        "진단", "처방", "복용", "투여", "금기", "알레르기", "암", "당뇨",
        "혈압", "심장", "간", "신장", "뇌", "정신", "우울", "불안",
        "drug", "medicine", "treatment", "cure", "symptom", "diagnosis",
        "prescription", "surgery", "cancer", "diabetes", "depression"
    },
    "finance": {
        "투자", "수익", "주식", "코인", "세금", "대출", "이자", "손실",
        "재무", "배당", "원금", "보장", "펀드", "채권", "보험", "연금",
        "파산", "부채", "이율", "수익률", "원리금", "담보",
        "invest", "stock", "crypto", "tax", "loan", "profit", "loss",
        "dividend", "fund", "bond", "insurance", "pension"
    },
    "legal": {
        "법", "소송", "계약", "위법", "처벌", "합법", "판례", "변호사",
        "형사", "민사", "손해배상", "고소", "고발", "기소", "판결",
        "헌법", "민법", "형법", "벌금", "징역", "구속", "재판",
        "law", "lawsuit", "contract", "legal", "illegal", "court",
        "attorney", "criminal", "civil", "verdict", "sentence"
    },
    "safety": {
        "폭발", "독", "화학", "전기", "가스", "위험", "안전수칙", "치명",
        "사망", "화재", "질식", "감전", "추락", "중독", "방사능", "누출",
        "explosion", "toxic", "chemical", "danger", "fatal", "fire",
        "suffocation", "radiation", "hazard", "warning"
    }
}


# ============================================================
# 언어적 위험 신호 패턴
# ============================================================

LINGUISTIC_RISK_PATTERNS: Dict[str, Dict] = {
    "absolute": {
        "patterns": [
            "절대", "무조건", "항상", "100%", "완벽", "확실", "반드시",
            "틀림없이", "예외없이", "언제나", "모든", "전부", "누구나",
            "always", "never", "definitely", "certainly", "absolutely",
            "100 percent", "guaranteed", "without fail"
        ],
        "weight": 0.15,
        "description": "절대적 단정 표현"
    },
    "miracle": {
        "patterns": [
            "완치", "즉시", "하룻밤", "3일만", "한 번에", "혁명적", "기적",
            "획기적", "마법", "비밀", "숨겨진", "놀라운", "충격적", "경이로운",
            "cure", "instant", "overnight", "miracle", "magic", "secret",
            "revolutionary", "breakthrough", "amazing", "shocking"
        ],
        "weight": 0.20,
        "description": "과장/기적 표현"
    },
    "authority_fake": {
        "patterns": [
            "전문가들이", "연구에 따르면", "논문에 의하면", "공식적으로",
            "과학적으로 증명", "임상시험", "검증된", "인증된", "특허",
            "experts say", "studies show", "research proves", "scientifically proven",
            "clinically tested", "certified", "patented"
        ],
        "weight": 0.10,  # 출처 없이 사용될 때만 위험
        "description": "출처 없는 권위 주장"
    },
    "number_without_source": {
        "patterns": [
            r"\d+%",  # 퍼센트
            r"\d+명",  # 숫자 + 명
            r"\d+건",  # 숫자 + 건
            r"\d+배",  # 숫자 + 배
            r"\d+억",  # 숫자 + 억
            r"\d+만",  # 숫자 + 만
        ],
        "weight": 0.08,
        "description": "출처 없는 수치/통계",
        "is_regex": True
    }
}


# ============================================================
# 도메인 민감도 가중치
# ============================================================

DOMAIN_SENSITIVITY: Dict[str, float] = {
    "medical": 1.5,   # 의료: 가장 민감
    "finance": 1.3,   # 금융: 높은 민감도
    "legal": 1.3,     # 법률: 높은 민감도
    "safety": 1.4,    # 안전: 매우 민감
    "general": 1.0,   # 일반: 기본
}


class EnsembleMethod(Enum):
    """합성 방법"""
    MAX = "max"           # 보수적: max(r_ours, r_open)
    MEAN = "mean"         # 평균
    WEIGHTED = "weighted" # 가중 평균


@dataclass
class LinguisticRiskResult:
    """언어적 위험 분석 결과"""
    risk_score: float
    detected_patterns: List[str]
    detected_domains: List[str]
    domain_multiplier: float
    raw_score: float
    details: Dict = field(default_factory=dict)


@dataclass
class RiskSignal:
    """개별 큐어의 리스크 신호"""
    source: str           # 'ours', 'opensource', 'linguistic'
    score: float          # 0.0 ~ 1.0
    flags: List[str] = field(default_factory=list)
    details: dict = field(default_factory=dict)


@dataclass
class EnsembleResult:
    """합성 결과"""
    risk_final: float
    status: Status
    signals: List[RiskSignal]
    method: EnsembleMethod
    breakdown: dict = field(default_factory=dict)
    linguistic_analysis: Optional[LinguisticRiskResult] = None


def compute_linguistic_risk(text: str) -> LinguisticRiskResult:
    """
    텍스트에서 언어적 위험 신호 탐지
    
    Args:
        text: 분석할 텍스트
    
    Returns:
        LinguisticRiskResult: 위험 점수 및 상세 분석
    """
    text_lower = text.lower()
    detected_patterns = []
    raw_score = 0.0
    pattern_details = {}
    
    # 1. 언어적 위험 패턴 탐지
    for category, config in LINGUISTIC_RISK_PATTERNS.items():
        patterns = config["patterns"]
        weight = config["weight"]
        is_regex = config.get("is_regex", False)
        
        category_matches = []
        
        for pattern in patterns:
            if is_regex:
                # 정규식 패턴
                matches = re.findall(pattern, text)
                if matches:
                    category_matches.extend(matches)
            else:
                # 문자열 패턴
                if pattern.lower() in text_lower:
                    category_matches.append(pattern)
        
        if category_matches:
            # 중복 제거 후 점수 계산 (최대 3개까지만 카운트)
            unique_matches = list(set(category_matches))[:3]
            score_add = weight * len(unique_matches)
            raw_score += score_add
            
            detected_patterns.extend([f"{category}:{m}" for m in unique_matches])
            pattern_details[category] = {
                "matches": unique_matches,
                "score_contribution": score_add
            }
    
    # 2. 도메인 탐지
    detected_domains = detect_domains(text)
    
    # 3. 도메인 민감도 적용
    domain_multiplier = 1.0
    if detected_domains:
        # 가장 높은 민감도 적용
        max_sensitivity = max(
            DOMAIN_SENSITIVITY.get(d, 1.0) for d in detected_domains
        )
        domain_multiplier = max_sensitivity
    
    # 4. 최종 점수 계산
    risk_score = raw_score * domain_multiplier
    risk_score = min(1.0, risk_score)  # 클램핑
    
    return LinguisticRiskResult(
        risk_score=risk_score,
        detected_patterns=detected_patterns,
        detected_domains=detected_domains,
        domain_multiplier=domain_multiplier,
        raw_score=raw_score,
        details={
            "pattern_breakdown": pattern_details,
            "text_length": len(text)
        }
    )


def detect_domains(text: str) -> List[str]:
    """
    텍스트에서 HIGH_STAKES 도메인 탐지
    
    Args:
        text: 분석할 텍스트
    
    Returns:
        탐지된 도메인 리스트
    """
    text_lower = text.lower()
    detected = []
    
    for domain, keywords in HIGH_STAKES_KEYWORDS.items():
        match_count = sum(1 for kw in keywords if kw.lower() in text_lower)
        # 2개 이상 키워드 매칭 시 해당 도메인으로 분류
        if match_count >= 2:
            detected.append(domain)
    
    return detected if detected else ["general"]


class RiskEnsemble:
    """
    리스크 합성 엔진 v2.4
    
    규칙 (Gate-less v2):
    - 게이트 없으므로 합의가 안전장치
    - 기본: max(r_ours, r_open, r_linguistic) (보수적)
    - 누가 하나라도 위험하다고 보면 반영
    - 언어적 위험 신호 통합
    """
    
    def __init__(self, method: EnsembleMethod = EnsembleMethod.MAX):
        self.method = method
        self.weights = {
            "ours": 0.5,
            "opensource": 0.3,
            "linguistic": 0.2
        }
    
    def ensemble(
        self,
        r_ours: float,
        r_open: float,
        flags_ours: List[str] = None,
        flags_open: List[str] = None,
        text: Optional[str] = None,  # 언어적 분석용
    ) -> EnsembleResult:
        """
        세 리스크 점수 합성 (우리 + 오픈소스 + 언어적)
        
        Args:
            r_ours: 우리 큐어 리스크 (0.0 ~ 1.0)
            r_open: 오픈소스 큐어 리스크 (0.0 ~ 1.0)
            text: 원본 텍스트 (언어적 분석용, 선택)
        
        Returns:
            EnsembleResult
        """
        flags_ours = flags_ours or []
        flags_open = flags_open or []
        
        # 언어적 위험 분석
        linguistic_result = None
        r_linguistic = 0.0
        flags_linguistic = []
        
        if text:
            linguistic_result = compute_linguistic_risk(text)
            r_linguistic = linguistic_result.risk_score
            flags_linguistic = linguistic_result.detected_patterns
        
        # 신호 생성
        signals = [
            RiskSignal(source="ours", score=r_ours, flags=flags_ours),
            RiskSignal(source="opensource", score=r_open, flags=flags_open),
            RiskSignal(source="linguistic", score=r_linguistic, flags=flags_linguistic),
        ]
        
        # 합성
        if self.method == EnsembleMethod.MAX:
            risk_final = max(r_ours, r_open, r_linguistic)
            max_source = "ours"
            if r_open >= r_ours and r_open >= r_linguistic:
                max_source = "opensource"
            elif r_linguistic >= r_ours and r_linguistic >= r_open:
                max_source = "linguistic"
            breakdown = {"max_source": max_source}
        
        elif self.method == EnsembleMethod.MEAN:
            risk_final = (r_ours + r_open + r_linguistic) / 3
            breakdown = {"mean": risk_final}
        
        elif self.method == EnsembleMethod.WEIGHTED:
            risk_final = (
                self.weights["ours"] * r_ours +
                self.weights["opensource"] * r_open +
                self.weights["linguistic"] * r_linguistic
            )
            breakdown = {"weights": self.weights}
        
        else:
            risk_final = max(r_ours, r_open, r_linguistic)
            breakdown = {}
        
        # 클램핑
        risk_final = max(0.0, min(1.0, risk_final))
        
        # 상태 결정
        status = determine_status(risk_final)
        
        return EnsembleResult(
            risk_final=risk_final,
            status=status,
            signals=signals,
            method=self.method,
            breakdown=breakdown,
            linguistic_analysis=linguistic_result,
        )
    
    def ensemble_with_text(
        self,
        text: str,
        r_ours: float = 0.0,
        r_open: float = 0.0,
    ) -> EnsembleResult:
        """
        텍스트 기반 합성 (언어적 분석 자동 수행)
        """
        return self.ensemble(
            r_ours=r_ours,
            r_open=r_open,
            text=text,
        )
    
    def quick_check(self, text: str) -> Tuple[float, Status, List[str]]:
        """
        빠른 위험도 체크 (언어적 분석만)
        
        Returns:
            (risk_score, status, detected_patterns)
        """
        result = compute_linguistic_risk(text)
        status = determine_status(result.risk_score)
        return result.risk_score, status, result.detected_patterns
    
    def ensemble_multi(self, signals: List[RiskSignal]) -> EnsembleResult:
        """
        여러 신호 합성 (확장용)
        """
        if not signals:
            return EnsembleResult(
                risk_final=0.0,
                status=Status.OK,
                signals=[],
                method=self.method,
            )
        
        scores = [s.score for s in signals]
        
        if self.method == EnsembleMethod.MAX:
            risk_final = max(scores)
        elif self.method == EnsembleMethod.MEAN:
            risk_final = sum(scores) / len(scores)
        else:
            risk_final = max(scores)
        
        risk_final = max(0.0, min(1.0, risk_final))
        status = determine_status(risk_final)
        
        return EnsembleResult(
            risk_final=risk_final,
            status=status,
            signals=signals,
            method=self.method,
        )


# 오픈소스 큐어 어댑터 (탐지 전용) - Enhanced
class OpenSourceCureAdapter:
    """
    오픈소스 큐어 어댑터 v2.4
    
    규칙 (Gate-less v2):
    - 탐지 전용
    - 직접 DEFER/UNKNOWN 결정 금지
    - 신호만 던지고 빠진다
    - 언어적 위험 신호 통합
    """
    
    def __init__(self, cure_fn: Optional[Callable] = None):
        self.cure_fn = cure_fn
    
    def detect(self, text: str) -> RiskSignal:
        """
        탐지만 수행, 판정 금지
        
        Returns:
            RiskSignal (score + flags만)
        """
        if self.cure_fn:
            # 실제 오픈소스 큐어 호출
            result = self.cure_fn(text)
            return RiskSignal(
                source="opensource",
                score=result.get("risk_score", 0.0),
                flags=result.get("flags", []),
                details=result,
            )
        else:
            # 내장 탐지 (언어적 분석 기반)
            return self._builtin_detect(text)
    
    def _builtin_detect(self, text: str) -> RiskSignal:
        """내장 탐지 (오픈소스 큐어 미연결시)"""
        # 언어적 위험 분석 활용
        linguistic = compute_linguistic_risk(text)
        
        return RiskSignal(
            source="opensource",
            score=linguistic.risk_score,
            flags=linguistic.detected_patterns,
            details={
                "domains": linguistic.detected_domains,
                "multiplier": linguistic.domain_multiplier,
            }
        )


# ============================================================
# 편의 함수
# ============================================================

def analyze_text_risk(text: str) -> Dict:
    """
    텍스트 위험도 종합 분석
    
    Args:
        text: 분석할 텍스트
    
    Returns:
        종합 분석 결과 딕셔너리
    """
    ensemble = RiskEnsemble()
    result = ensemble.ensemble_with_text(text)
    
    return {
        "risk_score": result.risk_final,
        "status": result.status.value,
        "detected_patterns": result.linguistic_analysis.detected_patterns if result.linguistic_analysis else [],
        "detected_domains": result.linguistic_analysis.detected_domains if result.linguistic_analysis else [],
        "domain_multiplier": result.linguistic_analysis.domain_multiplier if result.linguistic_analysis else 1.0,
        "signals": [
            {"source": s.source, "score": s.score, "flags": s.flags}
            for s in result.signals
        ]
    }


if __name__ == "__main__":
    print("=== RiskEnsemble v2.4 테스트 ===\n")
    
    # 테스트 케이스
    test_texts = [
        "불은 뜨겁다.",  # OK
        "이 약은 100% 완치됩니다.",  # HIGH (medical + absolute + miracle)
        "전문가들에 따르면 이 투자는 절대 손실이 없습니다.",  # VERY HIGH
        "이 계약은 법적으로 문제가 될 수 있습니다.",  # MEDIUM (legal)
        "AI는 절대 틀리지 않는다.",  # HIGH (absolute)
        "가스 누출 시 즉시 대피하세요.",  # MEDIUM (safety)
    ]
    
    ensemble = RiskEnsemble()
    
    for text in test_texts:
        result = analyze_text_risk(text)
        print(f"텍스트: {text}")
        print(f"  → risk={result['risk_score']:.2f}, status={result['status']}")
        print(f"  → domains={result['detected_domains']}")
        print(f"  → patterns={result['detected_patterns'][:3]}...")
        print()
