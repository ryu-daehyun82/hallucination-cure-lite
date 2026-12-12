# Claim Splitter - 문장을 검증 가능한 클레임 단위로 분해
# Gate-less v2.1: 구두점 기반 분리 개선

import re
from typing import List, Tuple
from dataclasses import dataclass

from .verdict import Claim, ClaimStatus


@dataclass
class SplitResult:
    """분해 결과"""
    original: str
    claims: List[Claim]
    conjunctions_found: List[str]


class ClaimSplitter:
    """
    문장 → 클레임 분해기
    
    원칙:
    1. 문장 전체를 뭉개지 않음
    2. 검증 가능한 최소 단위로 쪼갬
    3. 각 클레임은 독립적으로 판정 가능
    
    v2.1 변경:
    - 구두점 기반 분리 우선 (더 안전)
    - 연결어미 패턴 제거 (오분리 방지)
    """
    
    # 한국어 접속사 (문장 시작)
    KO_CONJUNCTIONS = [
        r"그리고\s+",
        r"또한\s+",
        r"뿐만\s*아니라\s+",
        r"게다가\s+",
        r"아울러\s+",
        r"더불어\s+",
        r"한편\s+",
        r"반면에?\s+",
        r"그러나\s+",
        r"하지만\s+",
        r"그런데\s+",
        r"따라서\s+",
        r"그러므로\s+",
        r"왜냐하면\s+",
    ]
    
    # 영어 접속사
    EN_CONJUNCTIONS = [
        r"\s+and\s+",
        r"\s+but\s+",
        r"\s+or\s+",
        r"\s+also\s+",
        r"\s+however\s+",
        r"\s+therefore\s+",
        r"\s+moreover\s+",
        r"\s+furthermore\s+",
        r",\s*and\s+",
        r",\s*but\s+",
        r";\s*",
    ]
    
    def __init__(self, min_claim_length: int = 5):
        self.min_claim_length = min_claim_length
        
        # 패턴 컴파일
        self.ko_pattern = re.compile(
            "(" + "|".join(self.KO_CONJUNCTIONS) + ")",
            re.IGNORECASE
        )
        self.en_pattern = re.compile(
            "(" + "|".join(self.EN_CONJUNCTIONS) + ")",
            re.IGNORECASE
        )
    
    def split(self, text: str) -> SplitResult:
        """문장을 클레임으로 분해"""
        text = text.strip()
        if not text:
            return SplitResult(original=text, claims=[], conjunctions_found=[])
        
        # 언어 감지
        is_korean = self._is_korean(text)
        
        # 분해
        if is_korean:
            parts, conjunctions = self._split_korean(text)
        else:
            parts, conjunctions = self._split_english(text)
        
        # 클레임 생성
        claims = []
        for part in parts:
            part = part.strip()
            # 끝 구두점 정리
            part = re.sub(r"[.,;]+$", "", part).strip()
            
            if len(part) >= self.min_claim_length:
                claims.append(Claim(
                    text=part,
                    status=ClaimStatus.UNKNOWN,
                    original_sentence=text
                ))
        
        # 분해 실패시 원본 그대로
        if not claims:
            claims = [Claim(
                text=text,
                status=ClaimStatus.UNKNOWN,
                original_sentence=text
            )]
        
        return SplitResult(
            original=text,
            claims=claims,
            conjunctions_found=conjunctions
        )
    
    def _is_korean(self, text: str) -> bool:
        """한국어 포함 여부"""
        korean_count = len(re.findall(r"[가-힣]", text))
        return korean_count > len(text) * 0.1
    
    def _split_korean(self, text: str) -> Tuple[List[str], List[str]]:
        """
        한국어 문장 분해 - 구두점 기반 우선
        
        분리 우선순위:
        1. 마침표 + 공백 (". ")
        2. 쉼표 + 공백 (", ")
        3. 접속사 (그리고, 하지만 등)
        """
        # 1. 마침표로 먼저 분리
        if ". " in text:
            parts = [p.strip() for p in text.split(". ") if p.strip()]
            if len(parts) > 1:
                return parts, ["."]
        
        # 2. 쉼표 + 공백으로 분리 ("~고, " "~며, " 형태)
        if ", " in text:
            parts = [p.strip() for p in text.split(", ") if p.strip()]
            if len(parts) > 1:
                return parts, [","]
        
        # 3. 접속사로 분리
        parts = self.ko_pattern.split(text)
        
        claims = []
        conjunctions = []
        
        for part in parts:
            part = part.strip()
            if not part:
                continue
            
            # 접속사인지 확인
            if self.ko_pattern.fullmatch(part + " "):
                conjunctions.append(part)
            else:
                claims.append(part)
        
        return claims, conjunctions
    
    def _split_english(self, text: str) -> Tuple[List[str], List[str]]:
        """영어 문장 분해"""
        parts = self.en_pattern.split(text)
        
        claims = []
        conjunctions = []
        
        for part in parts:
            part = part.strip()
            if not part:
                continue
            
            if self.en_pattern.fullmatch(" " + part + " "):
                conjunctions.append(part.strip())
            else:
                claims.append(part)
        
        return claims, conjunctions
    
    def split_batch(self, texts: List[str]) -> List[SplitResult]:
        """배치 분해"""
        return [self.split(text) for text in texts]


if __name__ == "__main__":
    print("=== ClaimSplitter v2.1 테스트 ===\n")
    
    splitter = ClaimSplitter()
    
    tests = [
        "불은 뜨겁고, 얼음은 차갑다.",
        "서울은 한국의 수도이며, 인구는 약 1천만명이다.",
        "AI는 모든 것을 알고 있다. 그리고 절대 틀리지 않는다.",
        "The sky is blue and the grass is green.",
        "Python is popular, but Rust is faster.",
    ]
    
    for text in tests:
        result = splitter.split(text)
        print(f"원본: {text}")
        print(f"클레임 수: {len(result.claims)}")
        for i, claim in enumerate(result.claims, 1):
            print(f"  {i}. {claim.text}")
        print()
