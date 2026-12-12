# Assertion Blocker - 단정 금지 룰 (출력 레벨)
# Gate-less v2: 게이트 없는 대신 이거 하나가 핵심 안전장치

import re
from typing import List, Tuple, Optional
from dataclasses import dataclass


@dataclass
class BlockResult:
    """차단 결과"""
    original: str
    blocked: bool
    reason: Optional[str] = None
    pattern_matched: Optional[str] = None


class AssertionBlocker:
    """
    단정 금지 룰
    
    금지 대상 (risk ≥ 0.35):
    - 수치 단정
    - 연도/시점 단정
    - 고유명사 단정
    - 인과관계 단정
    
    이 룰 하나만 제대로 지켜도
    게이트 없는 구조에서 사고율이 급감함
    """
    
    # 한국어 단정 패턴
    KO_ASSERTION_PATTERNS = [
        # 수치 단정
        (r'\d+(?:\.\d+)?(?:%|퍼센트|프로)\s*(?:이다|입니다|임)', 'numeric_assertion'),
        (r'정확히\s*\d+', 'exact_numeric'),
        (r'\d+(?:개|명|원|달러|만|억|조)\s*(?:이다|입니다)', 'numeric_assertion'),
        
        # 시점 단정
        (r'\d{4}년(?:\s*\d{1,2}월)?(?:\s*\d{1,2}일)?\s*(?:에|부터|까지)\s*(?:이다|입니다|였다)', 'temporal_assertion'),
        (r'(?:항상|언제나|늘)\s*.+(?:이다|입니다)', 'always_assertion'),
        (r'(?:절대|결코)\s*.+(?:않는다|없다|못한다)', 'never_assertion'),
        
        # 인과관계 단정
        (r'.+(?:때문에|으로\s*인해)\s*(?:반드시|확실히|틀림없이)', 'causal_assertion'),
        (r'(?:반드시|확실히|틀림없이)\s*.+(?:된다|한다|이다)', 'certain_assertion'),
        
        # 보편화 단정
        (r'(?:모든|전부|다)\s*.+(?:이다|입니다|한다)', 'universal_assertion'),
        (r'(?:아무도|누구도)\s*.+(?:않는다|없다|못한다)', 'universal_negative'),
    ]
    
    # 영어 단정 패턴
    EN_ASSERTION_PATTERNS = [
        # 수치 단정
        (r'exactly\s+\d+', 'exact_numeric'),
        (r'\d+(?:\.\d+)?%\s+(?:is|are|will)', 'numeric_assertion'),
        
        # 시점 단정
        (r'always\s+.+(?:is|are|will|does)', 'always_assertion'),
        (r'never\s+.+(?:is|are|will|does)', 'never_assertion'),
        
        # 인과관계 단정
        (r'(?:definitely|certainly|absolutely)\s+.+(?:is|are|will)', 'certain_assertion'),
        (r'(?:must|will\s+always)\s+.+', 'must_assertion'),
        
        # 보편화 단정
        (r'(?:all|every|each)\s+.+(?:is|are|will)', 'universal_assertion'),
        (r'(?:no|none|nobody)\s+.+(?:is|are|will|can)', 'universal_negative'),
    ]
    
    def __init__(self, risk_threshold: float = 0.35):
        """
        Args:
            risk_threshold: 이 값 이상이면 단정 금지 적용
        """
        self.risk_threshold = risk_threshold
        
        # 패턴 컴파일
        self.ko_patterns = [
            (re.compile(p, re.IGNORECASE), name)
            for p, name in self.KO_ASSERTION_PATTERNS
        ]
        self.en_patterns = [
            (re.compile(p, re.IGNORECASE), name)
            for p, name in self.EN_ASSERTION_PATTERNS
        ]
    
    def check(self, text: str, risk: float) -> BlockResult:
        """
        단정 표현 체크
        
        Args:
            text: 검사할 텍스트
            risk: 현재 리스크 점수
        
        Returns:
            BlockResult
        """
        # 리스크가 임계값 미만이면 허용
        if risk < self.risk_threshold:
            return BlockResult(original=text, blocked=False)
        
        # 언어 감지
        is_korean = self._is_korean(text)
        patterns = self.ko_patterns if is_korean else self.en_patterns
        
        # 패턴 매칭
        for pattern, name in patterns:
            if pattern.search(text):
                return BlockResult(
                    original=text,
                    blocked=True,
                    reason=f"assertion_blocked:{name}",
                    pattern_matched=name,
                )
        
        return BlockResult(original=text, blocked=False)
    
    def check_batch(self, texts: List[str], risk: float) -> List[BlockResult]:
        """배치 체크"""
        return [self.check(text, risk) for text in texts]
    
    def _is_korean(self, text: str) -> bool:
        """한국어 포함 여부"""
        korean_count = len(re.findall(r'[가-힣]', text))
        return korean_count > len(text) * 0.1
    
    def get_blocked_patterns(self, text: str) -> List[str]:
        """텍스트에서 발견된 모든 단정 패턴 반환"""
        found = []
        
        is_korean = self._is_korean(text)
        patterns = self.ko_patterns if is_korean else self.en_patterns
        
        for pattern, name in patterns:
            if pattern.search(text):
                found.append(name)
        
        return found


if __name__ == "__main__":
    print("=== AssertionBlocker 테스트 ===\n")
    
    blocker = AssertionBlocker(risk_threshold=0.35)
    
    # 테스트 케이스
    tests = [
        # (텍스트, 리스크)
        ("불은 뜨겁다.", 0.2),  # 낮은 리스크 → 허용
        ("불은 뜨겁다.", 0.5),  # 높은 리스크지만 단정 아님 → 허용
        ("성공률은 정확히 95.7%이다.", 0.5),  # 수치 단정 → 차단
        ("이 방법은 반드시 성공한다.", 0.6),  # 확실 단정 → 차단
        ("모든 사람은 이것을 좋아한다.", 0.5),  # 보편화 단정 → 차단
        ("AI will always be correct.", 0.5),  # 영어 always → 차단
        ("This definitely works.", 0.4),  # 영어 definitely → 차단
    ]
    
    for text, risk in tests:
        result = blocker.check(text, risk)
        status = "❌ 차단" if result.blocked else "✅ 허용"
        print(f"[risk={risk:.1f}] {text}")
        print(f"  → {status}")
        if result.reason:
            print(f"     이유: {result.reason}")
        print()
