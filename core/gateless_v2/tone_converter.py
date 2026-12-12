# Tone Converter - 단정 → 조건/범위 문장 변환
# Gate-less v2: 차단 대신 형태 변환으로 안전 확보

import re
from typing import List, Tuple, Optional
from dataclasses import dataclass

from .verdict import Status


@dataclass
class ConvertResult:
    """변환 결과"""
    original: str
    converted: str
    changed: bool
    rules_applied: List[str]


class ToneConverter:
    """
    톤 변환기
    
    원칙:
    - 차단 대신 형태 변환
    - 단정 → 조건/범위/가능성
    - 근거 없으면 톤 완화
    
    허용 대체 표현:
    - "일반적으로는…"
    - "맥락에 따라…"
    - "현재 정보 기준으로는…"
    - "확정하려면 추가 근거가 필요…"
    """
    
    # 한국어 변환 규칙 (패턴 → 대체)
    KO_CONVERSIONS = [
        # 확실성 → 가능성
        (r'확실히\s+', '아마도 '),
        (r'틀림없이\s+', '가능성이 높게 '),
        (r'반드시\s+', '일반적으로 '),
        (r'절대\s+', '대체로 '),
        (r'분명히\s+', '추정컨대 '),
        
        # 보편화 → 제한
        (r'모든\s+', '대부분의 '),
        (r'전부\s+', '상당수의 '),
        (r'항상\s+', '보통 '),
        (r'언제나\s+', '일반적으로 '),
        (r'아무도\s+', '거의 '),
        (r'누구도\s+', '대부분은 '),
        
        # 부정 보편화 → 제한
        (r'절대로?\s*(.+?)(?:않|없|못)', r'대체로 \1지 않'),
        (r'결코\s*(.+?)(?:않|없|못)', r'보통은 \1지 않'),
        
        # 수치 단정 → 범위
        (r'정확히\s*(\d+)', r'약 \1'),
        (r'(\d+(?:\.\d+)?%)\s*이다', r'\1 정도로 추정된다'),
        
        # 단정 종결 → 추정 종결
        (r'이다\.', '인 것으로 보인다.'),
        (r'입니다\.', '인 것으로 보입니다.'),
        (r'한다\.', '하는 경향이 있다.'),
        (r'합니다\.', '하는 경향이 있습니다.'),
    ]
    
    # 영어 변환 규칙
    EN_CONVERSIONS = [
        # 확실성 → 가능성
        (r'\bdefinitely\b', 'probably'),
        (r'\bcertainly\b', 'likely'),
        (r'\babsolutely\b', 'generally'),
        (r'\balways\b', 'usually'),
        (r'\bnever\b', 'rarely'),
        
        # 보편화 → 제한
        (r'\ball\b', 'most'),
        (r'\bevery\b', 'many'),
        (r'\bnone\b', 'few'),
        (r'\bnobody\b', 'few people'),
        
        # must → may
        (r'\bmust be\b', 'may be'),
        (r'\bwill always\b', 'tends to'),
        
        # is → appears/seems
        (r'\bis\s+(?=\w+ly\s+\w+)', 'appears to be '),
    ]
    
    # 상태별 접두사
    STATUS_PREFIXES = {
        Status.OK: "",
        Status.UNCERTAIN: "현재 정보 기준으로, ",
        Status.CONFLICT: "일부 관점에 따르면, ",
    }
    
    STATUS_PREFIXES_EN = {
        Status.OK: "",
        Status.UNCERTAIN: "Based on current information, ",
        Status.CONFLICT: "According to some perspectives, ",
    }
    
    def __init__(self):
        # 패턴 컴파일
        self.ko_rules = [
            (re.compile(p, re.IGNORECASE), r, f"ko_rule_{i}")
            for i, (p, r) in enumerate(self.KO_CONVERSIONS)
        ]
        self.en_rules = [
            (re.compile(p, re.IGNORECASE), r, f"en_rule_{i}")
            for i, (p, r) in enumerate(self.EN_CONVERSIONS)
        ]
    
    def convert(
        self,
        text: str,
        status: Status = Status.UNCERTAIN,
        add_prefix: bool = True,
    ) -> ConvertResult:
        """
        문장 톤 변환
        
        Args:
            text: 원본 텍스트
            status: 현재 상태 (UNCERTAIN/CONFLICT면 변환)
            add_prefix: 상태 접두사 추가 여부
        
        Returns:
            ConvertResult
        """
        # OK면 변환 없음
        if status == Status.OK:
            return ConvertResult(
                original=text,
                converted=text,
                changed=False,
                rules_applied=[],
            )
        
        # 언어 감지
        is_korean = self._is_korean(text)
        rules = self.ko_rules if is_korean else self.en_rules
        prefixes = self.STATUS_PREFIXES if is_korean else self.STATUS_PREFIXES_EN
        
        converted = text
        applied = []
        
        # 규칙 적용
        for pattern, replacement, rule_name in rules:
            new_text = pattern.sub(replacement, converted)
            if new_text != converted:
                converted = new_text
                applied.append(rule_name)
        
        # 접두사 추가
        if add_prefix and status in prefixes:
            prefix = prefixes[status]
            if prefix and not converted.startswith(prefix):
                converted = prefix + converted
                applied.append("prefix_added")
        
        return ConvertResult(
            original=text,
            converted=converted,
            changed=converted != text,
            rules_applied=applied,
        )
    
    def convert_batch(
        self,
        texts: List[str],
        status: Status = Status.UNCERTAIN,
    ) -> List[ConvertResult]:
        """배치 변환"""
        return [self.convert(text, status) for text in texts]
    
    def _is_korean(self, text: str) -> bool:
        """한국어 포함 여부"""
        korean_count = len(re.findall(r'[가-힣]', text))
        return korean_count > len(text) * 0.1
    
    def add_uncertainty_marker(self, text: str, claim_status: str) -> str:
        """
        불확실성 마커 추가
        
        claim_status: VERIFIED, ESTIMATED, UNKNOWN
        """
        markers = {
            "VERIFIED": "",
            "ESTIMATED": " (추정)",
            "UNKNOWN": " (확인 필요)",
        }
        marker = markers.get(claim_status, "")
        
        # 문장 끝에 마커 추가
        if marker:
            text = text.rstrip('.')
            text = f"{text}{marker}."
        
        return text


if __name__ == "__main__":
    print("=== ToneConverter 테스트 ===\n")
    
    converter = ToneConverter()
    
    # 테스트 케이스
    tests = [
        ("이 방법은 확실히 효과가 있다.", Status.UNCERTAIN),
        ("모든 사용자가 이것을 좋아한다.", Status.UNCERTAIN),
        ("성공률은 정확히 95%이다.", Status.CONFLICT),
        ("This is definitely correct.", Status.UNCERTAIN),
        ("All users prefer this method.", Status.CONFLICT),
    ]
    
    for text, status in tests:
        result = converter.convert(text, status)
        print(f"상태: {status.value}")
        print(f"원본: {text}")
        print(f"변환: {result.converted}")
        print(f"규칙: {result.rules_applied}")
        print()
