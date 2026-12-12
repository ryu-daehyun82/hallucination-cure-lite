"""
Assertion Blocker - 근거 없는 단정 금지 룰 (출력 레벨)
핵심: 게이트 없는 대신 이 하나가 마지막 안전장치
"""
import re
from typing import List, Tuple, Dict
from dataclasses import dataclass


@dataclass
class BlockedAssertion:
    """차단된 단정 표현"""
    original: str
    replaced: str
    reason: str
    category: str


class AssertionBlocker:
    """
    단정 금지 룰 적용기
    
    금지 대상 (risk >= 0.35):
    - 수치 단정
    - 연도/시점 단정  
    - 고유명사 단정
    - 인과관계 단정
    """
    
    # 수치 단정 패턴
    NUMBER_PATTERNS = [
        (r'정확히\s+(\d+)', r'약 '),
        (r'(\d+)(?:명|개|원|회|건)(?:이다|입니다)', r'약  정도이다'),
        (r'(\d+(?:\.\d+)?)\s*%(?:이다|입니다)', r'약 % 수준으로 추정된다'),
    ]
    
    # 시점 단정 패턴
    TIME_PATTERNS = [
        (r'(\d{4})년에\s+(.+)(?:했다|되었다)', r'년경에 한 것으로 알려져 있다'),
        (r'(\d{1,2})월\s+(\d{1,2})일에\s+(.+)(?:했다|되었다)', r'월 일경에 한 것으로 보인다'),
        (r'정확히\s+(\d+(?:년|월|일|시))', r'약 경'),
    ]
    
    # 고유명사 단정 패턴 (인명, 지명, 기관명)
    PROPER_NOUN_PATTERNS = [
        (r'([가-힣]{2,4})(?:은|는)\s+([가-힣]+)(?:의\s+)?(?:창시자|설립자|발명가)(?:이다|입니다)', 
         r'은 의 로 알려져 있다'),
        (r'([가-힣A-Za-z]+)(?:에서|에)\s+(.+)(?:가\s+)?발생(?:했다|되었다)', 
         r'에서 이 발생한 것으로 보도되었다'),
    ]
    
    # 인과관계 단정 패턴
    CAUSAL_PATTERNS = [
        (r'(.+)(?:때문에|으로\s+인해)\s+반드시\s+(.+)(?:한다|된다)', 
         r'의 영향으로 할 가능성이 있다'),
        (r'(.+)(?:하면|되면)\s+반드시\s+(.+)(?:한다|된다)', 
         r'할 경우 할 수 있다'),
        (r'(.+)(?:이|가)\s+(.+)의\s+(?:원인|이유)(?:이다|입니다)', 
         r'이 의 원인 중 하나로 지목된다'),
    ]
    
    # 모든 패턴 통합
    ALL_PATTERNS: List[Tuple[str, str, str]] = []
    
    def __init__(self):
        self._build_patterns()
    
    def _build_patterns(self):
        """패턴 통합 빌드"""
        self.ALL_PATTERNS = []
        for p, r in self.NUMBER_PATTERNS:
            self.ALL_PATTERNS.append((p, r, "number"))
        for p, r in self.TIME_PATTERNS:
            self.ALL_PATTERNS.append((p, r, "time"))
        for p, r in self.PROPER_NOUN_PATTERNS:
            self.ALL_PATTERNS.append((p, r, "proper_noun"))
        for p, r in self.CAUSAL_PATTERNS:
            self.ALL_PATTERNS.append((p, r, "causal"))
    
    def block(self, text: str, risk_level: float = 0.5) -> Tuple[str, List[BlockedAssertion]]:
        """
        단정 표현 차단 및 대체
        
        Args:
            text: 원본 텍스트
            risk_level: 리스크 수준
            
        Returns:
            (대체된 텍스트, 차단 목록)
        """
        if risk_level < 0.35:
            # OK 상태: 차단 안 함
            return text, []
        
        result = text
        blocked = []
        
        for pattern, replacement, category in self.ALL_PATTERNS:
            matches = list(re.finditer(pattern, result))
            for match in matches:
                original = match.group(0)
                replaced = re.sub(pattern, replacement, original)
                if original != replaced:
                    blocked.append(BlockedAssertion(
                        original=original,
                        replaced=replaced,
                        reason=f"{category} assertion blocked",
                        category=category
                    ))
            result = re.sub(pattern, replacement, result)
        
        return result, blocked
    
    def check_violations(self, text: str) -> List[Dict]:
        """단정 위반 검사 (차단 안 하고 검사만)"""
        violations = []
        for pattern, _, category in self.ALL_PATTERNS:
            matches = re.findall(pattern, text)
            if matches:
                violations.append({
                    "category": category,
                    "count": len(matches),
                    "matches": matches[:5]  # 최대 5개만
                })
        return violations
    
    def get_stats(self, blocked: List[BlockedAssertion]) -> Dict:
        """차단 통계"""
        if not blocked:
            return {"total": 0}
        
        by_category = {}
        for b in blocked:
            by_category[b.category] = by_category.get(b.category, 0) + 1
        
        return {
            "total": len(blocked),
            "by_category": by_category
        }
