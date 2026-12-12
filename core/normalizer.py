# Korean & English Normalizer
# 형태소/어간 정규화 - 표현 변형 내성 확보

import re
from typing import Set
from abc import ABC, abstractmethod


class BaseNormalizer(ABC):
    """정규화 기본 클래스"""
    
    @abstractmethod
    def normalize(self, text: str) -> str:
        """텍스트 정규화"""
        pass
    
    @abstractmethod
    def extract_tokens(self, text: str) -> Set[str]:
        """토큰 추출"""
        pass


class KoreanNormalizer(BaseNormalizer):
    """
    한국어 정규화기
    
    GPT 피드백 반영:
    - 종결/연결 어미 제거
    - 형용사 어간 통일
    - 조사 정규화
    """
    
    # 종결/연결 어미 (긴 것부터 처리)
    ENDINGS = [
        '습니다', '합니다', '입니다', '됩니다',
        '했다', '한다', '된다', '는다', '인다',
        '하다', '이다', '되다',
        '해요', '해', '야', '지', '네', '군',
        '다면', '라면', '면', '니까', '므로', '어서', '아서',
        '고', '며', '지만', '는데', '은데',
        '다', '요', '음', '함',
    ]
    
    # 형용사 어간 변환 (변형 → 기본형)
    ADJECTIVE_STEMS = {
        # 뜨겁다 계열
        '뜨거워': '뜨겁', '뜨거운': '뜨겁', '뜨거웠': '뜨겁', '뜨겁': '뜨겁',
        # 차갑다 계열
        '차가워': '차갑', '차가운': '차갑', '차가웠': '차갑', '차갑': '차갑',
        # 밝다 계열
        '밝아': '밝', '밝은': '밝', '밝았': '밝', '밝': '밝',
        # 어둡다 계열
        '어두워': '어둡', '어두운': '어둡', '어두웠': '어둡', '어둡': '어둡',
        # 크다 계열
        '커': '크', '큰': '크', '컸': '크', '크': '크',
        # 작다 계열
        '작아': '작', '작은': '작', '작았': '작', '작': '작',
        # 높다 계열
        '높아': '높', '높은': '높', '높았': '높', '높': '높',
        # 낮다 계열
        '낮아': '낮', '낮은': '낮', '낮았': '낮', '낮': '낮',
        # 빠르다 계열
        '빨라': '빠르', '빠른': '빠르', '빨랐': '빠르', '빠르': '빠르',
        # 느리다 계열
        '느려': '느리', '느린': '느리', '느렸': '느리', '느리': '느리',
        # 젖다 계열
        '젖어': '젖', '젖은': '젖', '젖었': '젖', '젖': '젖',
        # 마르다 계열
        '말라': '마르', '마른': '마르', '말랐': '마르', '마르': '마르',
        # 같다 계열
        '같아': '같', '같은': '같', '같았': '같', '같': '같',
        # 다르다 계열
        '달라': '다르', '다른': '다르', '달랐': '다르', '다르': '다르',
        # 있다 계열
        '있어': '있', '있는': '있', '있었': '있', '있': '있',
        # 없다 계열
        '없어': '없', '없는': '없', '없었': '없', '없': '없',
        # 좋다 계열
        '좋아': '좋', '좋은': '좋', '좋았': '좋', '좋': '좋',
        # 나쁘다 계열
        '나빠': '나쁘', '나쁜': '나쁘', '나빴': '나쁘', '나쁘': '나쁘',
        # 많다 계열
        '많아': '많', '많은': '많', '많았': '많', '많': '많',
        # 적다 계열
        '적어': '적', '적은': '적', '적었': '적', '적': '적',
    }
    
    # 조사
    PARTICLES = ['은', '는', '이', '가', '을', '를', '의', '에', '로', '으로', '와', '과', '도', '만', '까지', '부터']
    
    def normalize(self, text: str) -> str:
        """텍스트 정규화"""
        result = text.strip()
        
        # 1. 어미 제거 (긴 것부터)
        for ending in sorted(self.ENDINGS, key=len, reverse=True):
            if result.endswith(ending) and len(result) > len(ending):
                result = result[:-len(ending)]
                break
        
        # 2. 단어별 처리
        words = result.split()
        normalized_words = []
        
        for word in words:
            # 조사 분리
            core = word
            for p in sorted(self.PARTICLES, key=len, reverse=True):
                if word.endswith(p) and len(word) > len(p):
                    core = word[:-len(p)]
                    break
            
            # 어간 변환
            if core in self.ADJECTIVE_STEMS:
                core = self.ADJECTIVE_STEMS[core]
            
            normalized_words.append(core)
        
        result = ' '.join(normalized_words)
        
        # 3. 공백 정리
        result = ' '.join(result.split())
        
        return result
    
    def extract_tokens(self, text: str) -> Set[str]:
        """토큰 추출 (정규화 후)"""
        normalized = self.normalize(text)
        tokens = set()
        
        for word in normalized.split():
            if len(word) >= 2:  # 2글자 이상
                tokens.add(word)
                # 어간 추가
                if word in self.ADJECTIVE_STEMS:
                    tokens.add(self.ADJECTIVE_STEMS[word])
        
        return tokens


class EnglishNormalizer(BaseNormalizer):
    """
    영어 정규화기
    
    - 소문자 변환
    - 기본적인 형태소 처리
    """
    
    # 불용어
    STOPWORDS = {'a', 'an', 'the', 'is', 'are', 'was', 'were', 'be', 'been', 'being'}
    
    # 간단한 어미 변환
    SUFFIXES = [
        ('ies', 'y'),    # studies → study
        ('es', ''),      # goes → go
        ('s', ''),       # runs → run
        ('ed', ''),      # walked → walk
        ('ing', ''),     # running → run
        ('ly', ''),      # quickly → quick
    ]
    
    def normalize(self, text: str) -> str:
        """텍스트 정규화"""
        result = text.lower().strip()
        
        # 특수문자 제거 (알파벳, 숫자, 공백만)
        result = re.sub(r'[^a-z0-9\s]', ' ', result)
        
        # 단어별 처리
        words = result.split()
        normalized_words = []
        
        for word in words:
            if word in self.STOPWORDS:
                continue
            
            # 어미 처리
            for suffix, replacement in self.SUFFIXES:
                if word.endswith(suffix) and len(word) > len(suffix) + 2:
                    word = word[:-len(suffix)] + replacement
                    break
            
            if word:
                normalized_words.append(word)
        
        return ' '.join(normalized_words)
    
    def extract_tokens(self, text: str) -> Set[str]:
        """토큰 추출"""
        normalized = self.normalize(text)
        return {word for word in normalized.split() if len(word) >= 2}


# 테스트
if __name__ == "__main__":
    print("=" * 60)
    print("🧪 Normalizer 테스트")
    print("=" * 60)
    
    ko_norm = KoreanNormalizer()
    en_norm = EnglishNormalizer()
    
    # 한국어 테스트
    ko_tests = [
        "불은 뜨겁다",
        "불이 뜨거워",
        "불은 뜨거운 것이다",
        "참은 거짓이 아니다",
        "모순은 동시에 참일 수 없습니다",
    ]
    
    print("\n📝 한국어 정규화:")
    for text in ko_tests:
        normalized = ko_norm.normalize(text)
        tokens = ko_norm.extract_tokens(text)
        print(f"  '{text}'")
        print(f"    → '{normalized}'")
        print(f"    → {tokens}")
    
    # 영어 테스트
    en_tests = [
        "Fire is hot",
        "The fires are burning",
        "Contradictions cannot be true",
    ]
    
    print("\n📝 영어 정규화:")
    for text in en_tests:
        normalized = en_norm.normalize(text)
        tokens = en_norm.extract_tokens(text)
        print(f"  '{text}'")
        print(f"    → '{normalized}'")
        print(f"    → {tokens}")
