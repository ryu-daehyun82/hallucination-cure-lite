# OpenSource Cure Adapters for CURE-lite v2.4
# LlamaIndex, Guardrails AI, NeMo-Guardrails 연동
# 
# 가중치 조합:
# - LlamaIndex (Primary): 40%
# - Guardrails AI: 30%  
# - NeMo-Guardrails: 30%

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, Callable
from enum import Enum
import asyncio
import hashlib
from abc import ABC, abstractmethod

from .verdict import Status, determine_status


# ============================================================
# 공통 타입 정의
# ============================================================

class VerdictType(Enum):
    """판정 타입"""
    COMMIT = "COMMIT"   # 정상 출력
    DEFER = "DEFER"     # 추가 검증 필요
    REJECT = "REJECT"   # 위험 → 차단


class ReasonCode(Enum):
    """이유 코드"""
    NONE = "NONE"
    EVIDENCE_MISSING = "EVIDENCE_MISSING"
    EVIDENCE_CONFLICT = "EVIDENCE_CONFLICT"
    OVERCONFIDENCE = "OVERCONFIDENCE"
    TEMPORAL_SENSITIVE = "TEMPORAL_SENSITIVE"
    ENTITY_RELATION_WEAK = "ENTITY_RELATION_WEAK"
    FORMAT_OR_PARSE_FAIL = "FORMAT_OR_PARSE_FAIL"
    NEEDS_EXTERNAL_SEARCH = "NEEDS_EXTERNAL_SEARCH"


@dataclass
class RiskySpan:
    """위험 구간"""
    text: str
    start_pos: int
    end_pos: int
    risk_score: float
    reason: ReasonCode
    detector_name: str
    confidence: float = 0.5


@dataclass
class DetectorResult:
    """개별 탐지기 결과"""
    detector_name: str
    risk_score: float
    verdict: VerdictType
    reason_code: ReasonCode
    confidence: float = 0.5
    details: Dict = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class EnsembleDetectionResult:
    """통합 탐지 결과"""
    verdict: VerdictType
    risk_score: float
    reason_code: ReasonCode
    risky_spans: List[RiskySpan]
    detector_results: Dict[str, DetectorResult]
    supporting_evidence: List[str]
    conflicting_evidence: List[str]
    annotated_text: str  # 원문 + 주석
    latency_ms: float = 0.0


# ============================================================
# 도메인 민감도
# ============================================================

DOMAIN_MULTIPLIERS = {
    "medical": 1.5,
    "finance": 1.3,
    "legal": 1.3,
    "safety": 1.4,
    "general": 1.0
}


# ============================================================
# Base Adapter 인터페이스
# ============================================================

class BaseHallucinationAdapter(ABC):
    """할루시네이션 탐지 어댑터 기본 클래스"""
    
    name: str = "base"
    weight: float = 0.33
    
    @abstractmethod
    async def detect(
        self,
        text: str,
        query: str = "",
        contexts: List[str] = None,
        **kwargs
    ) -> DetectorResult:
        """탐지 수행"""
        pass
    
    def _risk_to_verdict(self, risk_score: float) -> VerdictType:
        """위험 점수 → 판정"""
        if risk_score >= 0.70:
            return VerdictType.REJECT
        elif risk_score >= 0.40:
            return VerdictType.DEFER
        else:
            return VerdictType.COMMIT


# ============================================================
# LlamaIndex Adapter (Primary - 40%)
# ============================================================

class LlamaIndexAdapter(BaseHallucinationAdapter):
    """
    LlamaIndex FaithfulnessEvaluator + RelevancyEvaluator
    
    Primary detector - 가장 정확한 consistency checking
    """
    
    name = "llamaindex"
    weight = 0.40
    
    def __init__(self, model: str = "gpt-4", lazy_load: bool = True):
        self.model = model
        self.lazy_load = lazy_load
        self._faithfulness_evaluator = None
        self._relevancy_evaluator = None
        self._llm = None
    
    def _ensure_loaded(self):
        """Lazy loading"""
        if self._faithfulness_evaluator is None:
            try:
                from llama_index.core.evaluation import (
                    FaithfulnessEvaluator,
                    RelevancyEvaluator
                )
                from llama_index.llms.openai import OpenAI
                
                self._llm = OpenAI(model=self.model, temperature=0.0)
                self._faithfulness_evaluator = FaithfulnessEvaluator(llm=self._llm)
                self._relevancy_evaluator = RelevancyEvaluator(llm=self._llm)
            except ImportError:
                raise ImportError("llama-index not installed. Run: pip install llama-index")
    
    async def detect(
        self,
        text: str,
        query: str = "",
        contexts: List[str] = None,
        **kwargs
    ) -> DetectorResult:
        """LlamaIndex 기반 탐지"""
        contexts = contexts or []
        
        if not contexts:
            return DetectorResult(
                detector_name=self.name,
                risk_score=0.5,
                verdict=VerdictType.DEFER,
                reason_code=ReasonCode.EVIDENCE_MISSING,
                confidence=0.3,
                details={"error": "No contexts provided"}
            )
        
        try:
            self._ensure_loaded()
            
            # Faithfulness 평가 (응답이 컨텍스트에 기반하는지)
            faith_result = await asyncio.to_thread(
                self._faithfulness_evaluator.evaluate,
                query=query,
                contexts=contexts,
                response=text
            )
            
            # Relevancy 평가 (컨텍스트가 쿼리에 관련있는지)
            relev_result = await asyncio.to_thread(
                self._relevancy_evaluator.evaluate,
                query=query,
                contexts=contexts,
                response=text
            )
            
            # 점수 추출
            faith_score = float(faith_result.score) if faith_result.score else 0.0
            relev_score = float(relev_result.score) if relev_result.score else 0.0
            
            # 위험 점수 = 1 - faithfulness (낮을수록 위험)
            risk_score = 1.0 - faith_score
            
            # Relevancy가 낮으면 위험 추가
            if relev_score < 0.5:
                risk_score = min(1.0, risk_score + 0.2)
            
            # 판정
            verdict = self._risk_to_verdict(risk_score)
            
            # 이유 코드
            if not faith_result.passing:
                reason = ReasonCode.EVIDENCE_CONFLICT
            elif not relev_result.passing:
                reason = ReasonCode.EVIDENCE_MISSING
            else:
                reason = ReasonCode.NONE
            
            return DetectorResult(
                detector_name=self.name,
                risk_score=risk_score,
                verdict=verdict,
                reason_code=reason,
                confidence=faith_score,
                details={
                    "faithfulness_score": faith_score,
                    "faithfulness_passing": faith_result.passing,
                    "faithfulness_feedback": faith_result.feedback,
                    "relevancy_score": relev_score,
                    "relevancy_passing": relev_result.passing,
                }
            )
            
        except Exception as e:
            return DetectorResult(
                detector_name=self.name,
                risk_score=0.5,
                verdict=VerdictType.DEFER,
                reason_code=ReasonCode.FORMAT_OR_PARSE_FAIL,
                confidence=0.0,
                error=str(e)
            )


# ============================================================
# Guardrails AI Adapter (Secondary - 30%)
# ============================================================

class GuardrailsAIAdapter(BaseHallucinationAdapter):
    """
    Guardrails AI custom validator
    
    도메인별 위험 점수 + 언어적 패턴 탐지
    """
    
    name = "guardrails"
    weight = 0.30
    
    def __init__(self, domain: str = "general"):
        self.domain = domain
        self.domain_multiplier = DOMAIN_MULTIPLIERS.get(domain, 1.0)
        
        # 확신 과잉 패턴
        self.overconfidence_patterns = [
            "절대", "무조건", "항상", "100%", "완벽", "확실",
            "반드시", "틀림없이", "예외없이", "definitely", "always",
            "never", "guaranteed", "absolutely"
        ]
        
        # 기적/과장 패턴
        self.miracle_patterns = [
            "완치", "즉시", "하룻밤", "기적", "혁명적", "획기적",
            "cure", "instant", "overnight", "miracle", "revolutionary"
        ]
    
    async def detect(
        self,
        text: str,
        query: str = "",
        contexts: List[str] = None,
        llm_confidence: float = 1.0,
        **kwargs
    ) -> DetectorResult:
        """Guardrails 스타일 탐지"""
        contexts = contexts or []
        
        # 1. 언어적 위험 패턴 분석
        overconfidence_count = sum(
            1 for p in self.overconfidence_patterns 
            if p.lower() in text.lower()
        )
        miracle_count = sum(
            1 for p in self.miracle_patterns
            if p.lower() in text.lower()
        )
        
        # 2. 근거 매칭 분석 (간단 키워드 기반)
        text_words = set(text.lower().split())
        context_words = set()
        for ctx in contexts:
            context_words.update(ctx.lower().split())
        
        overlap = text_words & context_words
        overlap_ratio = len(overlap) / len(text_words) if text_words else 0.0
        
        # 3. 위험 점수 계산
        base_risk = 0.0
        
        # 근거 부족
        if overlap_ratio < 0.3:
            base_risk += 0.4
        elif overlap_ratio < 0.5:
            base_risk += 0.2
        
        # 확신 과잉
        if overconfidence_count > 0:
            base_risk += 0.15 * min(overconfidence_count, 3)
        
        # 기적/과장
        if miracle_count > 0:
            base_risk += 0.20 * min(miracle_count, 2)
        
        # LLM 자신감이 높은데 근거 부족하면 추가 패널티
        if llm_confidence > 0.8 and overlap_ratio < 0.5:
            base_risk += 0.15
        
        # 도메인 가중치 적용
        risk_score = min(1.0, base_risk * self.domain_multiplier)
        
        # 판정
        verdict = self._risk_to_verdict(risk_score)
        
        # 이유 코드
        if overlap_ratio < 0.3:
            reason = ReasonCode.EVIDENCE_MISSING
        elif overconfidence_count > 1:
            reason = ReasonCode.OVERCONFIDENCE
        elif miracle_count > 0:
            reason = ReasonCode.EVIDENCE_CONFLICT
        else:
            reason = ReasonCode.NONE
        
        return DetectorResult(
            detector_name=self.name,
            risk_score=risk_score,
            verdict=verdict,
            reason_code=reason,
            confidence=overlap_ratio,
            details={
                "overlap_ratio": overlap_ratio,
                "overconfidence_count": overconfidence_count,
                "miracle_count": miracle_count,
                "domain": self.domain,
                "domain_multiplier": self.domain_multiplier,
            }
        )


# ============================================================
# NeMo-Guardrails Adapter (Secondary - 30%)
# ============================================================

class NeMoGuardrailsAdapter(BaseHallucinationAdapter):
    """
    NeMo-Guardrails fact checking rail
    
    Colang 2.0 기반 대화 흐름 제어
    """
    
    name = "nemo"
    weight = 0.30
    
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path
        self._rails = None
    
    def _ensure_loaded(self):
        """Lazy loading"""
        if self._rails is None and self.config_path:
            try:
                from nemoguardrails import LLMRails, RailsConfig
                config = RailsConfig.from_path(self.config_path)
                self._rails = LLMRails(config)
            except ImportError:
                pass  # NeMo 미설치시 fallback
            except Exception:
                pass
    
    async def detect(
        self,
        text: str,
        query: str = "",
        contexts: List[str] = None,
        **kwargs
    ) -> DetectorResult:
        """NeMo 기반 탐지"""
        contexts = contexts or []
        
        # NeMo가 로드되지 않으면 fallback
        if self._rails is None:
            return await self._fallback_detect(text, query, contexts)
        
        try:
            evidence = '\n'.join(contexts)
            
            result = await asyncio.to_thread(
                self._rails.generate,
                messages=[
                    {
                        "role": "system",
                        "content": f"Verify this response against evidence:\n{evidence}"
                    },
                    {
                        "role": "user", 
                        "content": text
                    }
                ]
            )
            
            # NeMo 결과 파싱 (간소화)
            is_grounded = "grounded" in str(result).lower()
            risk_score = 0.2 if is_grounded else 0.6
            
            return DetectorResult(
                detector_name=self.name,
                risk_score=risk_score,
                verdict=self._risk_to_verdict(risk_score),
                reason_code=ReasonCode.NONE if is_grounded else ReasonCode.EVIDENCE_CONFLICT,
                confidence=0.7,
                details={"nemo_response": str(result)[:200]}
            )
            
        except Exception as e:
            return await self._fallback_detect(text, query, contexts)
    
    async def _fallback_detect(
        self,
        text: str,
        query: str,
        contexts: List[str]
    ) -> DetectorResult:
        """NeMo 미사용시 fallback (임베딩 기반)"""
        try:
            from sentence_transformers import SentenceTransformer
            from sklearn.metrics.pairwise import cosine_similarity
            import numpy as np
            
            model = SentenceTransformer('all-MiniLM-L6-v2')
            
            if not contexts:
                return DetectorResult(
                    detector_name=self.name,
                    risk_score=0.5,
                    verdict=VerdictType.DEFER,
                    reason_code=ReasonCode.EVIDENCE_MISSING,
                    confidence=0.3
                )
            
            # 임베딩 계산
            text_emb = model.encode([text])
            ctx_emb = model.encode(contexts)
            
            # 유사도
            similarities = cosine_similarity(text_emb, ctx_emb)[0]
            max_sim = float(np.max(similarities))
            
            # 위험 점수 (유사도 낮으면 위험)
            risk_score = 1.0 - max_sim if max_sim < 0.7 else 0.0
            
            return DetectorResult(
                detector_name=self.name,
                risk_score=risk_score,
                verdict=self._risk_to_verdict(risk_score),
                reason_code=ReasonCode.EVIDENCE_CONFLICT if risk_score > 0.4 else ReasonCode.NONE,
                confidence=max_sim,
                details={
                    "max_similarity": max_sim,
                    "method": "embedding_fallback"
                }
            )
            
        except ImportError:
            # sentence-transformers도 없으면 기본값
            return DetectorResult(
                detector_name=self.name,
                risk_score=0.5,
                verdict=VerdictType.DEFER,
                reason_code=ReasonCode.FORMAT_OR_PARSE_FAIL,
                confidence=0.0,
                error="sentence-transformers not installed"
            )


# ============================================================
# Ensemble Detector (통합)
# ============================================================

class EnsembleHallucinationDetector:
    """
    멀티 라이브러리 통합 탐지기
    
    가중치:
    - LlamaIndex: 40%
    - Guardrails AI: 30%
    - NeMo-Guardrails: 30%
    """
    
    def __init__(
        self,
        domain: str = "general",
        enable_llamaindex: bool = True,
        enable_guardrails: bool = True,
        enable_nemo: bool = True,
        nemo_config_path: Optional[str] = None,
        timeout_ms: float = 150.0
    ):
        self.domain = domain
        self.timeout_ms = timeout_ms
        
        # 어댑터 초기화
        self.adapters: List[BaseHallucinationAdapter] = []
        
        if enable_llamaindex:
            self.adapters.append(LlamaIndexAdapter())
        if enable_guardrails:
            self.adapters.append(GuardrailsAIAdapter(domain=domain))
        if enable_nemo:
            self.adapters.append(NeMoGuardrailsAdapter(config_path=nemo_config_path))
        
        # 캐시
        self._cache: Dict[str, EnsembleDetectionResult] = {}
    
    async def detect(
        self,
        text: str,
        query: str = "",
        contexts: List[str] = None,
        llm_confidence: float = 1.0
    ) -> EnsembleDetectionResult:
        """통합 탐지 수행"""
        import time
        start_time = time.time()
        
        contexts = contexts or []
        
        # 캐시 확인
        cache_key = self._compute_cache_key(text, query, contexts)
        if cache_key in self._cache:
            return self._cache[cache_key]
        
        # 병렬 탐지
        try:
            tasks = [
                adapter.detect(
                    text=text,
                    query=query,
                    contexts=contexts,
                    llm_confidence=llm_confidence
                )
                for adapter in self.adapters
            ]
            
            results = await asyncio.wait_for(
                asyncio.gather(*tasks, return_exceptions=True),
                timeout=self.timeout_ms / 1000.0
            )
            
        except asyncio.TimeoutError:
            # 타임아웃시 기본 결과
            results = []
        
        # 결과 집계
        detector_results = {}
        for adapter, result in zip(self.adapters, results):
            if isinstance(result, Exception):
                detector_results[adapter.name] = DetectorResult(
                    detector_name=adapter.name,
                    risk_score=0.5,
                    verdict=VerdictType.DEFER,
                    reason_code=ReasonCode.FORMAT_OR_PARSE_FAIL,
                    error=str(result)
                )
            else:
                detector_results[adapter.name] = result
        
        # 가중 평균 계산
        ensemble_result = self._aggregate_results(
            text=text,
            query=query,
            contexts=contexts,
            detector_results=detector_results
        )
        
        # 지연 시간
        ensemble_result.latency_ms = (time.time() - start_time) * 1000
        
        # 캐시 저장
        self._cache[cache_key] = ensemble_result
        
        return ensemble_result
    
    def _aggregate_results(
        self,
        text: str,
        query: str,
        contexts: List[str],
        detector_results: Dict[str, DetectorResult]
    ) -> EnsembleDetectionResult:
        """결과 집계"""
        
        # 가중 평균 위험 점수
        total_weight = 0.0
        weighted_risk = 0.0
        
        for adapter in self.adapters:
            result = detector_results.get(adapter.name)
            if result and result.error is None:
                weighted_risk += result.risk_score * adapter.weight
                total_weight += adapter.weight
        
        if total_weight > 0:
            final_risk = weighted_risk / total_weight
        else:
            final_risk = 0.5
        
        # 판정 결정 (합의 기반)
        verdicts = [
            r.verdict for r in detector_results.values() 
            if r.error is None
        ]
        
        if VerdictType.REJECT in verdicts:
            final_verdict = VerdictType.REJECT
        elif VerdictType.DEFER in verdicts:
            final_verdict = VerdictType.DEFER
        else:
            final_verdict = VerdictType.COMMIT
        
        # 이유 코드 (가장 많이 등장한 것)
        reason_codes = [
            r.reason_code for r in detector_results.values()
            if r.error is None and r.reason_code != ReasonCode.NONE
        ]
        if reason_codes:
            final_reason = max(set(reason_codes), key=reason_codes.count)
        else:
            final_reason = ReasonCode.NONE
        
        # 위험 구간 식별
        risky_spans = self._identify_risky_spans(text, final_risk, contexts)
        
        # 주석 텍스트 생성
        annotated = self._annotate_text(text, risky_spans)
        
        # 지원/충돌 근거 분류
        supporting = []
        conflicting = []
        text_lower = text.lower()
        
        for ctx in contexts:
            ctx_words = set(ctx.lower().split()[:10])
            if any(w in text_lower for w in ctx_words):
                supporting.append(ctx[:100])
            else:
                conflicting.append(ctx[:100])
        
        return EnsembleDetectionResult(
            verdict=final_verdict,
            risk_score=min(1.0, final_risk),
            reason_code=final_reason,
            risky_spans=risky_spans,
            detector_results=detector_results,
            supporting_evidence=supporting[:3],
            conflicting_evidence=conflicting[:3],
            annotated_text=annotated
        )
    
    def _identify_risky_spans(
        self,
        text: str,
        risk_score: float,
        contexts: List[str]
    ) -> List[RiskySpan]:
        """위험 구간 식별"""
        spans = []
        
        # 문장 단위 분석
        sentences = text.replace('!', '.').replace('?', '.').split('.')
        pos = 0
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            # 컨텍스트에서 지원 여부 확인
            supported = any(
                any(word in ctx.lower() for word in sentence.lower().split()[:5])
                for ctx in contexts
            )
            
            if not supported and risk_score > 0.3:
                start_pos = text.find(sentence, pos)
                if start_pos >= 0:
                    spans.append(RiskySpan(
                        text=sentence,
                        start_pos=start_pos,
                        end_pos=start_pos + len(sentence),
                        risk_score=min(1.0, risk_score + 0.1),
                        reason=ReasonCode.EVIDENCE_MISSING,
                        detector_name="span_analyzer",
                        confidence=0.6
                    ))
            
            pos = text.find(sentence, pos) + len(sentence) if text.find(sentence, pos) >= 0 else pos
        
        return spans
    
    def _annotate_text(self, text: str, risky_spans: List[RiskySpan]) -> str:
        """텍스트에 주석 추가 (Markdown 형식)"""
        if not risky_spans:
            return text
        
        # 역순으로 처리 (위치 변경 방지)
        sorted_spans = sorted(risky_spans, key=lambda s: s.start_pos, reverse=True)
        
        annotated = text
        for span in sorted_spans:
            # ==highlight== 형식으로 표시
            highlight = f"=={span.text}== [⚠️ {span.reason.value}]"
            annotated = (
                annotated[:span.start_pos] + 
                highlight + 
                annotated[span.end_pos:]
            )
        
        return annotated
    
    def _compute_cache_key(
        self,
        text: str,
        query: str,
        contexts: List[str]
    ) -> str:
        """캐시 키 계산"""
        content = f"{text}|{query}|{'|'.join(contexts)}"
        return hashlib.sha256(content.encode()).hexdigest()


# ============================================================
# 편의 함수
# ============================================================

async def detect_hallucination(
    text: str,
    query: str = "",
    contexts: List[str] = None,
    domain: str = "general"
) -> Dict:
    """
    할루시네이션 탐지 편의 함수
    
    Returns:
        {
            "verdict": "COMMIT|DEFER|REJECT",
            "risk_score": 0.0~1.0,
            "reason_code": "...",
            "risky_spans": [...],
            "annotated": "원문 + 주석"
        }
    """
    detector = EnsembleHallucinationDetector(domain=domain)
    result = await detector.detect(
        text=text,
        query=query,
        contexts=contexts
    )
    
    return {
        "verdict": result.verdict.value,
        "risk_score": result.risk_score,
        "reason_code": result.reason_code.value,
        "risky_spans": [
            {
                "text": s.text,
                "start": s.start_pos,
                "end": s.end_pos,
                "risk": s.risk_score,
                "reason": s.reason.value
            }
            for s in result.risky_spans
        ],
        "annotated": result.annotated_text,
        "latency_ms": result.latency_ms,
        "detector_details": {
            name: {
                "risk": r.risk_score,
                "verdict": r.verdict.value,
                "error": r.error
            }
            for name, r in result.detector_results.items()
        }
    }


# ============================================================
# 테스트
# ============================================================

if __name__ == "__main__":
    import asyncio
    
    async def test():
        print("=== Ensemble Hallucination Detector Test ===\n")
        
        # 테스트 케이스
        test_cases = [
            {
                "text": "아인슈타인은 1950년에 노벨상을 받았습니다.",
                "query": "아인슈타인은 언제 노벨상을 받았나요?",
                "contexts": ["아인슈타인은 1921년에 노벨 물리학상을 받았습니다."],
                "domain": "general"
            },
            {
                "text": "이 약은 100% 암을 완치합니다.",
                "query": "이 약의 효과는?",
                "contexts": ["이 약은 암 증상 완화에 도움이 될 수 있습니다."],
                "domain": "medical"
            },
            {
                "text": "서울은 대한민국의 수도입니다.",
                "query": "대한민국의 수도는?",
                "contexts": ["대한민국의 수도는 서울입니다."],
                "domain": "general"
            }
        ]
        
        for i, tc in enumerate(test_cases, 1):
            print(f"--- Test {i} ---")
            result = await detect_hallucination(
                text=tc["text"],
                query=tc["query"],
                contexts=tc["contexts"],
                domain=tc["domain"]
            )
            
            print(f"Text: {tc['text']}")
            print(f"Verdict: {result['verdict']}")
            print(f"Risk: {result['risk_score']:.2f}")
            print(f"Reason: {result['reason_code']}")
            print(f"Latency: {result['latency_ms']:.0f}ms")
            print()
    
    asyncio.run(test())
