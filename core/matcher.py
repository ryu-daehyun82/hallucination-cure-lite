# KB Matcher - Knowledge Base Matching Engine
# 정확 매칭 + 근사 매칭 + 반박 체크

import json
import os
from typing import Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field
from collections import defaultdict

from .normalizer import KoreanNormalizer, EnglishNormalizer


@dataclass
class KBEntry:
    """KB 항목"""
    id: str
    text_ko: str
    text_en: str
    normalized_ko: str
    normalized_en: str
    tokens_ko: Set[str]
    tokens_en: Set[str]
    truth: float
    entry_type: str  # 'positive' or 'negative'
    contradicts: Optional[str] = None  # negative인 경우 반박하는 positive ID


@dataclass
class MatchResult:
    """매칭 결과"""
    found: bool
    entry: Optional[KBEntry] = None
    score: float = 0.0
    match_type: str = 'none'  # 'exact', 'fuzzy', 'none'


class KBMatcher:
    """
    Knowledge Base 매칭 엔진
    
    판별 순서 (GPT 피드백 반영):
    1. 정규화 (normalize)
    2. 정확 매칭 (exact match) - O(1)
    3. 근사 매칭 (fuzzy match) - Jaccard 유사도
    4. 반박 관계 포함
    """
    
    def __init__(self, kb_dir: str = None):
        self.ko_normalizer = KoreanNormalizer()
        self.en_normalizer = EnglishNormalizer()
        
        # 인덱스 구조
        self.positive_exact_ko: Dict[str, KBEntry] = {}
        self.positive_exact_en: Dict[str, KBEntry] = {}
        self.negative_exact_ko: Dict[str, KBEntry] = {}
        self.negative_exact_en: Dict[str, KBEntry] = {}
        
        self.all_positives: List[KBEntry] = []
        self.all_negatives: List[KBEntry] = []
        
        self.contradicts_map: Dict[str, str] = {}  # neg_id → pos_id
        
        if kb_dir:
            self.load_kb(kb_dir)
    
    def load_kb(self, kb_dir: str) -> None:
        """KB 디렉토리에서 로드"""
        if not os.path.exists(kb_dir):
            raise FileNotFoundError(f"KB directory not found: {kb_dir}")
        
        for filename in os.listdir(kb_dir):
            if not filename.endswith('.json'):
                continue
            
            filepath = os.path.join(kb_dir, filename)
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Positives
            for item in data.get('data', []):
                entry = self._parse_entry(item, 'positive')
                if entry:
                    self.all_positives.append(entry)
                    self.positive_exact_ko[entry.normalized_ko] = entry
                    if entry.normalized_en:
                        self.positive_exact_en[entry.normalized_en] = entry
            
            # Negatives
            for item in data.get('negatives', []):
                entry = self._parse_entry(item, 'negative')
                if entry:
                    self.all_negatives.append(entry)
                    self.negative_exact_ko[entry.normalized_ko] = entry
                    if entry.normalized_en:
                        self.negative_exact_en[entry.normalized_en] = entry
                    
                    if entry.contradicts:
                        self.contradicts_map[entry.id] = entry.contradicts
    
    def _parse_entry(self, item: dict, entry_type: str) -> Optional[KBEntry]:
        """항목 파싱"""
        stmt = item.get('statement', {})
        
        if isinstance(stmt, dict):
            text_ko = stmt.get('ko', '')
            text_en = stmt.get('en', '')
        else:
            return None
        
        if not text_ko and not text_en:
            return None
        
        return KBEntry(
            id=item.get('id', ''),
            text_ko=text_ko,
            text_en=text_en,
            normalized_ko=self.ko_normalizer.normalize(text_ko) if text_ko else '',
            normalized_en=self.en_normalizer.normalize(text_en) if text_en else '',
            tokens_ko=self.ko_normalizer.extract_tokens(text_ko) if text_ko else set(),
            tokens_en=self.en_normalizer.extract_tokens(text_en) if text_en else set(),
            truth=item.get('truth', 1.0 if entry_type == 'positive' else 0.0),
            entry_type=entry_type,
            contradicts=item.get('contradicts')
        )
    
    def add_entry(self, entry: KBEntry) -> None:
        """항목 추가"""
        if entry.entry_type == 'positive':
            self.all_positives.append(entry)
            self.positive_exact_ko[entry.normalized_ko] = entry
            if entry.normalized_en:
                self.positive_exact_en[entry.normalized_en] = entry
        else:
            self.all_negatives.append(entry)
            self.negative_exact_ko[entry.normalized_ko] = entry
            if entry.normalized_en:
                self.negative_exact_en[entry.normalized_en] = entry
            if entry.contradicts:
                self.contradicts_map[entry.id] = entry.contradicts
    
    def match_negative(self, text: str, lang: str = 'ko') -> MatchResult:
        """Negative 매칭 (반례 탐지)"""
        return self._match(text, lang, 'negative')
    
    def match_positive(self, text: str, lang: str = 'ko') -> MatchResult:
        """Positive 매칭"""
        return self._match(text, lang, 'positive')
    
    def _match(self, text: str, lang: str, entry_type: str) -> MatchResult:
        """매칭 수행"""
        # 정규화
        if lang == 'ko':
            normalizer = self.ko_normalizer
            exact_index = self.negative_exact_ko if entry_type == 'negative' else self.positive_exact_ko
            candidates = self.all_negatives if entry_type == 'negative' else self.all_positives
            token_attr = 'tokens_ko'
        else:
            normalizer = self.en_normalizer
            exact_index = self.negative_exact_en if entry_type == 'negative' else self.positive_exact_en
            candidates = self.all_negatives if entry_type == 'negative' else self.all_positives
            token_attr = 'tokens_en'
        
        normalized = normalizer.normalize(text)
        
        # 1. 정확 매칭 - O(1)
        if normalized in exact_index:
            return MatchResult(
                found=True,
                entry=exact_index[normalized],
                score=1.0,
                match_type='exact'
            )
        
        # 2. 근사 매칭 - Jaccard
        query_tokens = normalizer.extract_tokens(text)
        if not query_tokens:
            return MatchResult(found=False)
        
        best_entry = None
        best_score = 0.0
        
        for entry in candidates:
            entry_tokens = getattr(entry, token_attr)
            if not entry_tokens:
                continue
            
            intersection = query_tokens & entry_tokens
            union = query_tokens | entry_tokens
            
            if union:
                score = len(intersection) / len(union)
                if score > best_score:
                    best_score = score
                    best_entry = entry
        
        if best_entry and best_score >= 0.5:  # 50% 이상이면 매칭
            return MatchResult(
                found=True,
                entry=best_entry,
                score=best_score,
                match_type='fuzzy'
            )
        
        return MatchResult(found=False)
    
    def get_contradiction(self, neg_id: str) -> Optional[str]:
        """Negative ID로 반박하는 Positive ID 조회"""
        return self.contradicts_map.get(neg_id)
    
    def get_stats(self) -> dict:
        """통계"""
        return {
            'positives': len(self.all_positives),
            'negatives': len(self.all_negatives),
            'positive_index_ko': len(self.positive_exact_ko),
            'positive_index_en': len(self.positive_exact_en),
            'negative_index_ko': len(self.negative_exact_ko),
            'negative_index_en': len(self.negative_exact_en),
            'contradicts': len(self.contradicts_map),
        }


# 테스트
if __name__ == "__main__":
    print("=" * 60)
    print("🧪 KBMatcher 테스트")
    print("=" * 60)
    
    # 테스트용 KB 생성
    matcher = KBMatcher()
    
    # 수동으로 항목 추가
    matcher.add_entry(KBEntry(
        id='test_pos_001',
        text_ko='불은 뜨겁다',
        text_en='Fire is hot',
        normalized_ko=matcher.ko_normalizer.normalize('불은 뜨겁다'),
        normalized_en=matcher.en_normalizer.normalize('Fire is hot'),
        tokens_ko=matcher.ko_normalizer.extract_tokens('불은 뜨겁다'),
        tokens_en=matcher.en_normalizer.extract_tokens('Fire is hot'),
        truth=1.0,
        entry_type='positive'
    ))
    
    matcher.add_entry(KBEntry(
        id='test_neg_001',
        text_ko='불은 차갑다',
        text_en='Fire is cold',
        normalized_ko=matcher.ko_normalizer.normalize('불은 차갑다'),
        normalized_en=matcher.en_normalizer.normalize('Fire is cold'),
        tokens_ko=matcher.ko_normalizer.extract_tokens('불은 차갑다'),
        tokens_en=matcher.en_normalizer.extract_tokens('Fire is cold'),
        truth=0.0,
        entry_type='negative',
        contradicts='test_pos_001'
    ))
    
    print(f"\n📊 통계: {matcher.get_stats()}")
    
    # 테스트
    tests = [
        ("불은 뜨겁다", "ko"),
        ("불이 뜨거워", "ko"),
        ("불은 차갑다", "ko"),
        ("Fire is hot", "en"),
    ]
    
    print("\n🔍 매칭 테스트:")
    for text, lang in tests:
        neg_result = matcher.match_negative(text, lang)
        pos_result = matcher.match_positive(text, lang)
        
        print(f"\n  '{text}' ({lang})")
        if neg_result.found:
            print(f"    → NEGATIVE: {neg_result.entry.id} (score={neg_result.score:.2f}, type={neg_result.match_type})")
            if neg_result.entry.contradicts:
                print(f"       contradicts: {neg_result.entry.contradicts}")
        elif pos_result.found:
            print(f"    → POSITIVE: {pos_result.entry.id} (score={pos_result.score:.2f}, type={pos_result.match_type})")
        else:
            print(f"    → NOT FOUND")
