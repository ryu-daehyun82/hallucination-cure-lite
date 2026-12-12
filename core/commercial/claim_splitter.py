"""
Claim Splitter - 문장을 클레임 단위로 분해
"""
import re
from typing import List, Tuple
from .verdict import Claim, ClaimStatus


class ClaimSplitter:
    """문장을 개별 클레임으로 분해"""
    
    # 분해 패턴
    SPLIT_PATTERNS = [
        r'[,，](?=\s*(?:그리고|또한|그러나|하지만|반면|또|및))',
        r'(?<=다)[.。](?=\s*[가-힣A-Z])',
        r'(?<=요)[.。](?=\s*[가-힣A-Z])',
        r'[;；]',
    ]
    
    # 단정 표현 패턴 (위험도 높음)
    ASSERTION_PATTERNS = [
        (r'반드시\s+.+(?:이다|한다)', 0.3),
        (r'확실히\s+.+(?:이다|한다)', 0.3),
        (r'분명히\s+.+(?:이다|한다)', 0.25),
        (r'틀림없이\s+.+(?:이다|한다)', 0.3),
        (r'\d+(?:년|월|일|시|개|명|원|%)', 0.2),  # 수치 포함
        (r'[가-힣]+은\s+[가-힣]+이다', 0.15),  # A는 B이다
    ]
    
    # 불확실 표현 패턴 (위험도 낮음)
    UNCERTAIN_PATTERNS = [
        r'아마도',
        r'~일\s*수\s*있',
        r'가능성이\s*있',
        r'추정',
        r'일반적으로',
        r'대체로',
        r'보통',
    ]
    
    def split(self, text: str) -> List[str]:
        """텍스트를 클레임 단위로 분리"""
        # 기본 문장 분리
        sentences = re.split(r'[.。!?！？]\s*', text)
        sentences = [s.strip() for s in sentences if s.strip()]
        
        claims = []
        for sent in sentences:
            # 복합 문장 추가 분리
            sub_claims = self._split_compound(sent)
            claims.extend(sub_claims)
        
        return claims
    
    def _split_compound(self, sentence: str) -> List[str]:
        """복합 문장을 더 작은 클레임으로 분리"""
        for pattern in self.SPLIT_PATTERNS:
            parts = re.split(pattern, sentence)
            if len(parts) > 1:
                return [p.strip() for p in parts if p.strip()]
        return [sentence]
    
    def analyze(self, text: str) -> List[Claim]:
        """텍스트를 분석하여 Claim 객체 리스트 반환"""
        raw_claims = self.split(text)
        result = []
        
        for claim_text in raw_claims:
            status, confidence = self._classify_claim(claim_text)
            result.append(Claim(
                text=claim_text,
                status=status,
                confidence=confidence
            ))
        
        return result
    
    def _classify_claim(self, claim: str) -> Tuple[ClaimStatus, float]:
        """클레임 분류 및 신뢰도 계산"""
        # 불확실 표현 체크
        for pattern in self.UNCERTAIN_PATTERNS:
            if re.search(pattern, claim):
                return ClaimStatus.ESTIMATED, 0.6
        
        # 단정 표현 체크
        risk_sum = 0.0
        for pattern, risk in self.ASSERTION_PATTERNS:
            if re.search(pattern, claim):
                risk_sum += risk
        
        if risk_sum >= 0.5:
            return ClaimStatus.UNKNOWN, 1.0 - risk_sum
        elif risk_sum >= 0.2:
            return ClaimStatus.ESTIMATED, 0.8 - risk_sum
        else:
            return ClaimStatus.VERIFIED, 0.9
    
    def get_risk_score(self, claims: List[Claim]) -> float:
        """클레임 리스트의 전체 리스크 점수"""
        if not claims:
            return 0.0
        
        weights = {
            ClaimStatus.VERIFIED: 0.0,
            ClaimStatus.ESTIMATED: 0.3,
            ClaimStatus.UNKNOWN: 0.7
        }
        
        total_risk = sum(weights[c.status] * (1 - c.confidence) 
                        for c in claims)
        return min(1.0, total_risk / len(claims))
