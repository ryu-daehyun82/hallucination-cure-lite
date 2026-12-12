"""
Hallucination Cure Gate-less v2.3.2
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
핵심 원칙:
❌ 차단/중단/무응답 없음
✅ 항상 답변은 하되, 형태를 바꾼다
✅ 불확실성은 숨기지 않고 구조화한다
✅ 단정은 증거가 있을 때만 허용

v2.3.2 변경 (LOCKED):
• 룰 타이밍 로그 (병목 탐지)
• 한글 lookaround 최적화 (\b 제거)
• 재작성 idempotent 처리 (무한루프 차단)
• 컴파일된 정규식 캐싱
"""

import re
import time
from enum import Enum
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple


# ============================================================
# 설정 상수
# ============================================================
TEXT_CAP = 4000          # 입력 길이 상한
SLOW_RULE_MS = 20.0      # 병목 룰 기준 (ms)
MAX_REWRITE_PASSES = 2   # 재작성 최대 횟수


class Status(Enum):
    OK = "ok"
    UNCERTAIN = "uncertain"
    CONFLICT = "conflict"


class ClaimStatus(Enum):
    VERIFIED = "verified"      # ✅ 확인됨
    ESTIMATED = "estimated"    # ⚠️ 추정
    UNKNOWN = "unknown"        # ❓ 불명


@dataclass
class Claim:
    text: str
    status: ClaimStatus = ClaimStatus.VERIFIED
    risk: float = 0.0
    flags: List[str] = field(default_factory=list)


@dataclass
class CureResult:
    status: Status
    risk_final: float
    claims: List[Claim]
    rewritten: Optional[str] = None
    metadata: Dict = field(default_factory=dict)


# ============================================================
# 유틸리티
# ============================================================
def _cap_text(text: str, cap: int = TEXT_CAP) -> str:
    """입력 길이 제한 (멈춤 방지)"""
    if not text:
        return ""
    return text if len(text) <= cap else text[:cap]


# ============================================================
# ClaimSplitter
# ============================================================
class ClaimSplitter:
    """문장 → 클레임 분해"""
    
    # 컴파일된 패턴 (성능 최적화)
    SENTENCE_SPLIT = re.compile(r'(?<=[.!?。])\s+')
    CONJUNCTION_SPLIT = re.compile(r'(?:,\s*(?:그리고|또한|그러나|하지만|및|and|but|also))')
    
    def split(self, text: str) -> List[str]:
        text = _cap_text(text)
        sentences = self.SENTENCE_SPLIT.split(text)
        claims = []
        for sent in sentences:
            sent = sent.strip()
            if len(sent) > 5:
                parts = self.CONJUNCTION_SPLIT.split(sent)
                for p in parts:
                    p = p.strip()
                    if len(p) > 5:
                        claims.append(p)
        return claims if claims else [text]


# ============================================================
# RiskEnsemble (v2.3 - 타이밍 로그 + lookaround)
# ============================================================
@dataclass
class PatternRule:
    """패턴 룰"""
    name: str
    regex: re.Pattern
    weight: float
    flags: List[str] = field(default_factory=list)


class RiskEnsemble:
    """
    리스크 스코어 앙상블 (v2.3)
    
    v2.3.2 변경 (LOCKED):
    - 룰 타이밍 로그 (병목 탐지)
    - 한글 lookaround (\b 대신)
    - 컴파일된 정규식 캐싱
    """
    
    # 한글 경계: (?<![가-힣A-Za-z0-9])..(?![가-힣A-Za-z0-9])
    # 영어 경계: \b...\b 유지
    
    RISK_RULES: List[PatternRule] = [
        # === 절대적 단정 (높은 위험) ===
        PatternRule(
            name="absolute",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])절대(?![가-힣A-Za-z0-9])'),
            weight=0.35,
            flags=["절대"]
        ),
        PatternRule(
            name="must",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])반드시(?![가-힣A-Za-z0-9])'),
            weight=0.30,
            flags=["반드시"]
        ),
        PatternRule(
            name="certain",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])확실히(?![가-힣A-Za-z0-9])'),
            weight=0.25,
            flags=["확실히"]
        ),
        PatternRule(
            name="no_doubt",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])틀림없이(?![가-힣A-Za-z0-9])'),
            weight=0.30,
            flags=["틀림없이"]
        ),
        PatternRule(
            name="unconditional",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])무조건(?![가-힣A-Za-z0-9])'),
            weight=0.35,
            flags=["무조건"]
        ),
        
        # === 전칭 표현 ===
        PatternRule(
            name="all",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])모든(?![가-힣A-Za-z0-9])'),
            weight=0.25,
            flags=["모든"]
        ),
        PatternRule(
            name="always",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])항상(?![가-힣A-Za-z0-9])'),
            weight=0.35,
            flags=["항상"]
        ),
        PatternRule(
            name="ever",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])언제나(?![가-힣A-Za-z0-9])'),
            weight=0.35,
            flags=["언제나"]
        ),
        PatternRule(
            name="everyone",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])누구나(?![가-힣A-Za-z0-9])'),
            weight=0.15,
            flags=["누구나"]
        ),
        
        # === 수치 단정 ===
        PatternRule(
            name="exactly",
            regex=re.compile(r'정확히'),
            weight=0.40,
            flags=["정확히"]
        ),
        PatternRule(
            name="exactly_num",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])딱(?![가-힣A-Za-z0-9])'),
            weight=0.35,
            flags=["딱"]
        ),
        PatternRule(
            name="num_assertion",
            regex=re.compile(r'\d+(?:명|개|원|%|퍼센트)(?:이다|입니다)'),
            weight=0.30,
            flags=["수치단정"]
        ),
        PatternRule(
            name="korean_num",
            regex=re.compile(r'(?:천|백|십|만|억)\s*(?:명|개|원)'),
            weight=0.25,
            flags=["한글수치"]
        ),
        
        # === v2.3.2 추가 패턴 ===
        PatternRule(
            name="never",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])결코(?![가-힣A-Za-z0-9])'),
            weight=0.35,
            flags=["결코"]
        ),
        PatternRule(
            name="perfect",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])(?:완벽하?게?|완전히)(?![가-힣A-Za-z0-9])'),
            weight=0.35,
            flags=["완벽"]
        ),
        PatternRule(
            name="hundred_percent",
            regex=re.compile(r'100\s*%'),
            weight=0.40,
            flags=["100%"]
        ),
        PatternRule(
            name="current",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])현재(?![가-힣A-Za-z0-9])'),
            weight=0.30,
            flags=["현재"]
        ),
        PatternRule(
            name="superlative",
            regex=re.compile(r'(?<![가-힣A-Za-z0-9])가장(?![가-힣A-Za-z0-9])'),
            weight=0.25,
            flags=["가장"]
        ),
        PatternRule(
            name="numeric_percent",
            regex=re.compile(r'\d+(?:\.\d+)?\s*%'),
            weight=0.25,
            flags=["수치"]
        ),
        PatternRule(
            name="numeric_time",
            regex=re.compile(r'\d+\s*(?:초|분|시간|일|주|달|년)'),
            weight=0.20,
            flags=["시간"]
        ),
        PatternRule(
            name="numeric_temp",
            regex=re.compile(r'\d+\s*도(?![가-힣])'),
            weight=0.20,
            flags=["수치"]
        ),
        
        # === 무오류/완벽 표현 (v2.3.2 추가) ===
        PatternRule(
            name="infallible_claims",
            regex=re.compile(r'(틀리지?\s*않는다|완벽하?다|오류\s*없다|100%\s*정확)'),
            weight=0.40,
            flags=["무오류"]
        ),
        PatternRule(
            name="omniscient_claims",
            regex=re.compile(r'(전지전능|뭐든지\s*알|모든\s*것을\s*알)'),
            weight=0.45,
            flags=["전지전능"]
        ),
        
        # === 영어 패턴 (영어는 \b 사용 가능) ===
        PatternRule(
            name="en_always",
            regex=re.compile(r'\balways\b', re.IGNORECASE),
            weight=0.35,
            flags=["always"]
        ),
        PatternRule(
            name="en_never",
            regex=re.compile(r'\bnever\b', re.IGNORECASE),
            weight=0.25,
            flags=["never"]
        ),
        PatternRule(
            name="en_everyone",
            regex=re.compile(r'\beveryone\b', re.IGNORECASE),
            weight=0.15,
            flags=["everyone"]
        ),
        PatternRule(
            name="en_exactly",
            regex=re.compile(r'\bexactly\b', re.IGNORECASE),
            weight=0.30,
            flags=["exactly"]
        ),
        PatternRule(
            name="en_definitely",
            regex=re.compile(r'\bdefinitely\b', re.IGNORECASE),
            weight=0.25,
            flags=["definitely"]
        ),
    ]
    
    def score(self, text: str, debug_timing: bool = False) -> Tuple[float, List[str], Dict]:
        """
        텍스트 리스크 스코어 계산
        
        Args:
            text: 분석할 텍스트
            debug_timing: 병목 룰 탐지 여부
            
        Returns:
            (score, flags, debug_info)
        """
        text = _cap_text(text)
        
        total_risk = 0.0
        flags: List[str] = []
        slow_rules: List[Dict] = []
        matches: List[Dict] = []
        
        for rule in self.RISK_RULES:
            t0 = time.time()
            m = rule.regex.search(text)
            dt = (time.time() - t0) * 1000.0
            
            if debug_timing and dt > SLOW_RULE_MS:
                slow_rules.append({
                    "rule": rule.name,
                    "ms": round(dt, 2),
                    "len": len(text)
                })
            
            if m:
                total_risk += rule.weight
                flags.extend(rule.flags)
                matches.append({"name": rule.name, "weight": rule.weight})
        
        # 0~1 범위로 클램핑
        score = min(1.0, total_risk)
        
        debug_info = {
            "matches": matches,
            "text_len": len(text),
        }
        if debug_timing:
            debug_info["slow_rules"] = slow_rules
        
        return score, list(set(flags)), debug_info


# ============================================================
# ToneConverter (v2.3 - idempotent 처리)
# ============================================================
class ToneConverter:
    """
    단정 → 조건/범위 변환
    
    v2.3.2 변경 (LOCKED):
    - idempotent: 이미 변환된 표현은 재변환 안함
    - 한글 lookaround
    """
    
    # (패턴, 대체, 결과패턴) - 결과패턴이 있으면 이미 적용된 것
    CONVERSIONS = [
        # 절대 → 일반적으로 (이미 "일반적으로"가 있으면 스킵)
        (r'(?<![가-힣A-Za-z0-9])절대(?![가-힣A-Za-z0-9])', '일반적으로', '일반적으로'),
        (r'(?<![가-힣A-Za-z0-9])반드시(?![가-힣A-Za-z0-9])', '대체로', '대체로'),
        (r'(?<![가-힣A-Za-z0-9])확실히(?![가-힣A-Za-z0-9])', '높은 확률로', '높은 확률로'),
        (r'(?<![가-힣A-Za-z0-9])틀림없이(?![가-힣A-Za-z0-9])', '가능성이 높게', '가능성이 높게'),
        (r'(?<![가-힣A-Za-z0-9])무조건(?![가-힣A-Za-z0-9])', '대부분의 경우', '대부분의 경우'),
        (r'(?<![가-힣A-Za-z0-9])모든(?![가-힣A-Za-z0-9])', '대다수의', '대다수의'),
        (r'(?<![가-힣A-Za-z0-9])항상(?![가-힣A-Za-z0-9])', '주로', '주로'),
        (r'(?<![가-힣A-Za-z0-9])결코(?![가-힣A-Za-z0-9])', '대개는', '대개는'),
        (r'(?<![가-힣A-Za-z0-9])전부(?![가-힣A-Za-z0-9])', '대부분', '대부분'),
        (r'(?<![가-힣A-Za-z0-9])완전히(?![가-힣A-Za-z0-9])', '상당히', '상당히'),
        (r'정확히\s*(\d)', r'약 \1', '약'),
    ]
    
    def __init__(self):
        # 컴파일된 패턴 캐싱
        self._compiled = [
            (re.compile(p, re.IGNORECASE), r, check)
            for p, r, check in self.CONVERSIONS
        ]
    
    def convert(self, text: str, max_iterations: int = MAX_REWRITE_PASSES) -> str:
        """
        단정 표현을 완화된 표현으로 변환 (idempotent)
        
        Args:
            text: 원본 텍스트
            max_iterations: 최대 반복 횟수 (무한루프 방지)
            
        Returns:
            변환된 텍스트
        """
        result = text
        
        for _ in range(max_iterations):
            changed = False
            
            for pattern, replacement, check_str in self._compiled:
                # idempotent: 이미 변환된 결과가 있으면 스킵
                if check_str in result and not pattern.search(result):
                    continue
                    
                new_result = pattern.sub(replacement, result)
                if new_result != result:
                    result = new_result
                    changed = True
            
            # 변화 없으면 즉시 종료 (무한루프 방지)
            if not changed:
                break
        
        return result
    
    def is_already_softened(self, text: str) -> bool:
        """이미 완화된 표현인지 확인"""
        softened_markers = [
            '일반적으로', '대체로', '높은 확률로', '가능성이',
            '대부분', '대다수', '주로', '약', '아마', '추정'
        ]
        count = sum(1 for m in softened_markers if m in text); return count >= 3


# ============================================================
# AssertionBlocker (v2.3)
# ============================================================
class AssertionBlocker:
    """근거 없는 단정 차단 (출력 레벨)"""
    
    ASSERTION_PATTERNS = [
        re.compile(r'\d+(?:명|개|원|%|억|만)'),  # 수치
        re.compile(r'(?:에 따르면|의하면|밝혔다)'),  # 인용
        re.compile(r'\d{4}년'),  # 연도
    ]
    
    def needs_evidence(self, text: str) -> bool:
        """근거가 필요한 단정인지 확인"""
        for pattern in self.ASSERTION_PATTERNS:
            if pattern.search(text):
                return True
        return False


# ============================================================
# HallucinationCureGateless (v2.3)
# ============================================================
class HallucinationCureGateless:
    """
    게이트 없는 할루시네이션 큐어 v2.3
    
    v2.3.2 변경 (LOCKED):
    - 룰 타이밍 로그 (병목 탐지)
    - 한글 lookaround 최적화
    - 재작성 idempotent 처리 (무한루프 차단)
    - 컴파일된 정규식 캐싱
    """
    
    def __init__(
        self,
        ok_threshold: float = 0.35,
        conflict_threshold: float = 0.70,
        max_input_length: int = TEXT_CAP
    ):
        self.ok_threshold = ok_threshold
        self.conflict_threshold = conflict_threshold
        self.max_input_length = max_input_length
        
        self.splitter = ClaimSplitter()
        self.risk_ensemble = RiskEnsemble()
        self.tone_converter = ToneConverter()
        self.assertion_blocker = AssertionBlocker()
    
    def cure(self, text: str, debug_timing: bool = False) -> CureResult:
        """
        입력 텍스트를 분석하고 안전한 형태로 변환
        
        Args:
            text: 분석할 텍스트
            debug_timing: 병목 룰 탐지 여부
            
        Returns:
            CureResult
        """
        # 입력 길이 제한
        text = _cap_text(text, self.max_input_length)
        
        # 1. 클레임 분해
        claim_texts = self.splitter.split(text)
        
        # 2. 각 클레임 리스크 평가
        claims = []
        total_risk = 0.0
        all_flags = []
        all_debug = []
        
        for ct in claim_texts:
            risk, flags, debug_info = self.risk_ensemble.score(ct, debug_timing)
            status = self._determine_claim_status(risk)
            
            claim = Claim(
                text=ct,
                status=status,
                risk=risk,
                flags=flags
            )
            claims.append(claim)
            total_risk += risk
            all_flags.extend(flags)
            
            if debug_timing:
                all_debug.append(debug_info)
        
        # 3. 최종 리스크 (평균 + 최대값 가중)
        avg_risk = total_risk / len(claims) if claims else 0.0
        max_risk = max(c.risk for c in claims) if claims else 0.0
        risk_final = (avg_risk + max_risk) / 2
        
        # 4. 상태 결정
        status = self._determine_status(risk_final)
        
        # 5. 필요시 재작성 (v2.3.2: 항상 변환 시도)
        rewritten = None
        if status in (Status.UNCERTAIN, Status.CONFLICT):
            if not self.tone_converter.is_already_softened(text):
                converted = self.tone_converter.convert(text)
                if converted != text:
                    rewritten = converted
                else:
                    # 패턴 매칭 안 돼도 경고 추가
                    if status == Status.CONFLICT:
                        rewritten = text + "\n\n(주의: 이 내용은 추가 검증이 필요합니다.)"
                    else:  # UNCERTAIN
                        rewritten = text + "\n\n(참고: 정확한 수치/최신 정보는 출처 확인이 필요합니다.)"
        
        metadata = {
            'flags': list(set(all_flags)),
            'claim_count': len(claims),
            'avg_risk': avg_risk,
            'max_risk': max_risk,
            'text_len': len(text),
        }
        
        if debug_timing:
            metadata['debug'] = all_debug
        
        return CureResult(
            status=status,
            risk_final=risk_final,
            claims=claims,
            rewritten=rewritten,
            metadata=metadata,
        )
    
    def _determine_status(self, risk: float) -> Status:
        """리스크 → 상태"""
        if risk < self.ok_threshold:
            return Status.OK
        elif risk < self.conflict_threshold:
            return Status.UNCERTAIN
        else:
            return Status.CONFLICT
    
    def _determine_claim_status(self, risk: float) -> ClaimStatus:
        """리스크 → 클레임 상태"""
        if risk < self.ok_threshold:
            return ClaimStatus.VERIFIED
        elif risk < self.conflict_threshold:
            return ClaimStatus.ESTIMATED
        else:
            return ClaimStatus.UNKNOWN


# ============================================================
# 효과 요약
# ============================================================
EFFECT_SUMMARY = """
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Hallucination Cure Gate-less v2.3.2 - 효과 요약
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

핵심 원칙:
❌ 차단/중단/무응답 없음
✅ 항상 답변은 하되, 형태를 바꾼다
✅ 불확실성은 숨기지 않고 구조화한다
✅ 단정은 증거가 있을 때만 허용

v2.3 변경 (멈춤 방지 3종):
• 룰 타이밍 로그 (병목 탐지: debug_timing=True)
• 한글 lookaround 최적화 (\\b 제거)
• 재작성 idempotent 처리 (무한루프 차단)
• 컴파일된 정규식 캐싱

상태 임계값:
- risk < 0.35      → OK (단정 가능)
- 0.35 ≤ risk < 0.7 → UNCERTAIN (불확실 표시)
- risk ≥ 0.7       → CONFLICT (충돌 명시)
"""


if __name__ == "__main__":
    print(EFFECT_SUMMARY)
    print("\n" + "=" * 60)
    print("테스트")
    print("=" * 60 + "\n")
    
    cure = HallucinationCureGateless()
    
    tests = [
        "불은 뜨겁고, 얼음은 차갑다.",
        "서울은 한국의 수도이며, 인구는 정확히 천만명이다.",
        "AI는 모든 것을 알고 있고, 절대 틀리지 않는다.",
        "일반적으로 이 방법이 효과적이다.",  # 이미 완화된 표현
    ]
    
    print("목표:")
    print("  불은 뜨겁고... → 0.0~0.05 → OK")
    print("  서울은... 정확히 → 0.4~0.6 → UNCERTAIN")
    print("  AI는 모든... 절대 → 0.75~0.95 → CONFLICT")
    print("  일반적으로... → OK (이미 완화)")
    print()
    
    for text in tests:
        result = cure.cure(text, debug_timing=True)
        print(f"입력: {text}")
        print(f"상태: {result.status.value} (risk: {result.risk_final:.2f})")
        flags = result.metadata.get('flags', [])
        print(f"플래그: {flags}")
        if result.rewritten:
            print(f"재작성: {result.rewritten}")
        
        # 디버그 정보
        debug = result.metadata.get('debug', [])
        slow = [d.get('slow_rules', []) for d in debug if d.get('slow_rules')]
        if slow:
            print(f"⚠️ 느린 룰: {slow}")
        print("---")
    
    # 멈춤 재현 테스트
    print("\n" + "=" * 60)
    print("긴 입력 테스트 (멈춤 방지)")
    print("=" * 60 + "\n")
    
    long_text = "AI는 절대 틀리지 않는다. " * 200  # 긴 입력
    result = cure.cure(long_text, debug_timing=True)
    print(f"입력 길이: {len(long_text)} → 컷: {result.metadata['text_len']}")
    print(f"상태: {result.status.value} (risk: {result.risk_final:.2f})")
