"""
Tone Converter - 단정 표현을 조건/범위 표현으로 변환
핵심: 답변 차단 없이 형태만 바꿔서 안전하게
"""
import re
from typing import List, Tuple, Dict


class ToneConverter:
    """
    단정형 문장을 조건형/범위형으로 변환
    
    원칙:
    - 답변은 항상 한다
    - 형태만 바꾼다
    - 불확실성을 숨기지 않는다
    """
    
    # 단정 → 조건 변환 규칙
    CONVERSION_RULES: List[Tuple[str, str]] = [
        # 강한 단정
        (r'반드시\s+(.+)(?:이다|한다)', r'일반적으로 인 경우가 많다'),
        (r'확실히\s+(.+)(?:이다|한다)', r'대체로 로 보인다'),
        (r'분명히\s+(.+)(?:이다|한다)', r'맥락상 일 가능성이 높다'),
        (r'틀림없이\s+(.+)(?:이다|한다)', r'현재 정보 기준으로 로 추정된다'),
        
        # A는 B이다 패턴
        (r'([가-힣]+)(?:은|는)\s+([가-힣]+)이다', r'은 로 알려져 있다'),
        
        # 수치 단정
        (r'(\d+)(?:년|월|일)에\s+(.+)했다', r'경에 한 것으로 보인다'),
        (r'정확히\s+(\d+)', r'약 '),
        (r'(\d+)%이다', r'약 % 수준이다'),
        
        # 인과관계 단정
        (r'(.+)(?:때문에|으로 인해)\s+반드시\s+(.+)', r'의 영향으로 할 가능성이 있다'),
    ]
    
    # 조건 표현 삽입 템플릿
    CONDITION_TEMPLATES = {
        "general": "일반적으로 {}",
        "context": "맥락에 따라 {}",
        "current": "현재 정보 기준으로는 {}",
        "need_verify": "확정하려면 추가 근거가 필요하지만, {}",
        "possible": "{}일 가능성이 있다",
    }
    
    def convert(self, text: str, risk_level: float = 0.5) -> str:
        """
        텍스트의 단정 표현을 조건 표현으로 변환
        
        Args:
            text: 원본 텍스트
            risk_level: 리스크 수준 (높을수록 더 많이 변환)
        """
        result = text
        
        # 리스크에 따라 변환 강도 조절
        if risk_level < 0.35:
            # OK: 변환 안 함
            return result
        elif risk_level < 0.7:
            # UNCERTAIN: 부분 변환
            result = self._apply_partial_conversion(text)
        else:
            # CONFLICT: 전체 변환
            result = self._apply_full_conversion(text)
        
        return result
    
    def _apply_partial_conversion(self, text: str) -> str:
        """부분 변환 (UNCERTAIN 상태)"""
        result = text
        # 강한 단정만 변환
        for pattern, replacement in self.CONVERSION_RULES[:4]:
            result = re.sub(pattern, replacement, result)
        return result
    
    def _apply_full_conversion(self, text: str) -> str:
        """전체 변환 (CONFLICT 상태)"""
        result = text
        # 모든 규칙 적용
        for pattern, replacement in self.CONVERSION_RULES:
            result = re.sub(pattern, replacement, result)
        return result
    
    def add_uncertainty_marker(self, text: str, template_key: str = "general") -> str:
        """불확실성 마커 추가"""
        template = self.CONDITION_TEMPLATES.get(template_key, "{}")
        return template.format(text)
    
    def soften_numbers(self, text: str) -> str:
        """수치 표현 완화"""
        # 정확한 수치 → 약/대략
        result = re.sub(r'(?<!약\s)(\d{4})년', r'약 년경', text)
        result = re.sub(r'(?<!약\s)(\d+)(?:명|개|원|회)', r'약 ', result)
        return result
    
    def get_conversion_stats(self, original: str, converted: str) -> Dict:
        """변환 통계"""
        return {
            "original_length": len(original),
            "converted_length": len(converted),
            "changed": original != converted,
            "softened_count": sum(1 for r in self.CONVERSION_RULES 
                                  if re.search(r[0], original))
        }
