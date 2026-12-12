"""
Output Formatter - 상태별 출력 포맷팅
OK / UNCERTAIN / CONFLICT 각각 다른 형태로 출력
"""
from typing import List
from .verdict import Status, Claim, ClaimStatus, CureResult


class OutputFormatter:
    """상태에 따른 출력 포맷터"""
    
    CLAIM_MARKERS = {
        ClaimStatus.VERIFIED: "✅",
        ClaimStatus.ESTIMATED: "⚠️",
        ClaimStatus.UNKNOWN: "❓",
    }
    
    def format(self, result: CureResult, include_markers: bool = True) -> str:
        if result.status == Status.OK:
            return self._format_ok(result, include_markers)
        elif result.status == Status.UNCERTAIN:
            return self._format_uncertain(result, include_markers)
        else:
            return self._format_conflict(result, include_markers)
    
    def _format_ok(self, result: CureResult, include_markers: bool) -> str:
        lines = []
        for claim in result.claims:
            if include_markers:
                marker = self.CLAIM_MARKERS.get(claim.status, "")
                lines.append(f"{marker} {claim.text}")
            else:
                lines.append(claim.text)
        return " ".join(lines) if lines else result.output
    
    def _format_uncertain(self, result: CureResult, include_markers: bool) -> str:
        verified = []
        uncertain = []
        
        for claim in result.claims:
            if claim.status == ClaimStatus.VERIFIED:
                verified.append(claim)
            else:
                uncertain.append(claim)
        
        lines = []
        
        if verified:
            lines.append("확인된 사실:")
            for c in verified:
                marker = self.CLAIM_MARKERS[c.status] if include_markers else "-"
                lines.append(f"  {marker} {c.text}")
        
        if uncertain:
            lines.append("")
            lines.append("불확실한 부분:")
            for c in uncertain:
                marker = self.CLAIM_MARKERS[c.status] if include_markers else "-"
                lines.append(f"  {marker} {c.text}")
                if c.status == ClaimStatus.ESTIMATED:
                    lines.append("    (일반적인 경우를 기준으로 한 추정)")
                elif c.status == ClaimStatus.UNKNOWN:
                    lines.append("    (현재 근거로 확정 불가)")
        
        return chr(10).join(lines)
    
    def _format_conflict(self, result: CureResult, include_markers: bool) -> str:
        lines = ["다음 정보에는 근거 충돌이 있습니다.", ""]
        
        for claim in result.claims:
            marker = self.CLAIM_MARKERS.get(claim.status, "-") if include_markers else "-"
            lines.append(f"  {marker} {claim.text}")
        
        lines.append("")
        lines.append("현재로서는 어느 쪽이 확정적이라고 말하기 어렵습니다.")
        lines.append("추가 맥락(출처, 시점, 기준)이 있으면 더 정확히 판단할 수 있습니다.")
        
        return chr(10).join(lines)
    
    def format_simple(self, result: CureResult) -> str:
        status_text = {
            Status.OK: "[OK]",
            Status.UNCERTAIN: "[주의]",
            Status.CONFLICT: "[충돌]"
        }
        prefix = status_text.get(result.status, "")
        return f"{prefix} {result.output}"
    
    def format_json_friendly(self, result: CureResult) -> dict:
        return {
            "status": result.status.value,
            "risk_score": round(result.risk_score, 3),
            "claims": [
                {
                    "text": c.text,
                    "status": c.status.value,
                    "marker": self.CLAIM_MARKERS.get(c.status, ""),
                    "confidence": round(c.confidence, 2)
                }
                for c in result.claims
            ],
            "formatted_output": self.format(result, include_markers=False),
            "metadata": result.metadata
        }
