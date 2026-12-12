"""
Risk Ensemble - 우리큐어 + 오픈소스 큐어 리스크 합성
핵심: max(r_ours, r_open) - 보수적 접근
"""
from typing import Optional, Dict, Any
from dataclasses import dataclass


@dataclass
class RiskSignal:
    """개별 큐어의 리스크 신호"""
    score: float  # 0.0 ~ 1.0
    source: str   # "ours" or "opensource"
    flags: Dict[str, bool] = None
    details: str = ""
    
    def __post_init__(self):
        if self.flags is None:
            self.flags = {}


class RiskEnsemble:
    """
    두 큐어의 리스크를 합성
    
    규칙:
    - 게이트 없음 (차단 안 함)
    - 보수적 접근: max(r_ours, r_open)
    - 신호만 합성, 판단은 상위에서
    """
    
    def __init__(self):
        self.last_ours: Optional[RiskSignal] = None
        self.last_open: Optional[RiskSignal] = None
    
    def ensemble(
        self, 
        r_ours: float, 
        r_open: float,
        ours_flags: Dict[str, bool] = None,
        open_flags: Dict[str, bool] = None
    ) -> float:
        """
        리스크 합성 (보수적)
        
        Args:
            r_ours: 우리 큐어 리스크 (0.0~1.0)
            r_open: 오픈소스 큐어 리스크 (0.0~1.0)
            
        Returns:
            합성된 최종 리스크
        """
        # 신호 저장
        self.last_ours = RiskSignal(
            score=r_ours, 
            source="ours",
            flags=ours_flags or {}
        )
        self.last_open = RiskSignal(
            score=r_open, 
            source="opensource",
            flags=open_flags or {}
        )
        
        # 핵심: 보수적 합성
        return max(r_ours, r_open)
    
    def ensemble_weighted(
        self, 
        r_ours: float, 
        r_open: float,
        weight_ours: float = 0.6,
        weight_open: float = 0.4
    ) -> float:
        """
        가중 평균 합성 (덜 보수적)
        주의: 기본 ensemble()보다 위험할 수 있음
        """
        self.last_ours = RiskSignal(score=r_ours, source="ours")
        self.last_open = RiskSignal(score=r_open, source="opensource")
        
        weighted = (r_ours * weight_ours) + (r_open * weight_open)
        # 하지만 어느 하나라도 0.7 이상이면 그 값 사용
        if r_ours >= 0.7 or r_open >= 0.7:
            return max(r_ours, r_open)
        return weighted
    
    def get_dominant_source(self) -> str:
        """어느 큐어가 더 높은 리스크를 감지했는지"""
        if self.last_ours is None or self.last_open is None:
            return "unknown"
        if self.last_ours.score > self.last_open.score:
            return "ours"
        elif self.last_open.score > self.last_ours.score:
            return "opensource"
        else:
            return "equal"
    
    def get_combined_flags(self) -> Dict[str, bool]:
        """양쪽 플래그 합침"""
        flags = {}
        if self.last_ours and self.last_ours.flags:
            flags.update({f"ours_{k}": v for k, v in self.last_ours.flags.items()})
        if self.last_open and self.last_open.flags:
            flags.update({f"open_{k}": v for k, v in self.last_open.flags.items()})
        return flags
