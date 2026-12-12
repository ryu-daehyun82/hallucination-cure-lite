# Output Formatter - 상태별 출력 포맷팅
# Gate-less v2: 차단 없이 형태로 안전 표현

from typing import List, Optional
from dataclasses import dataclass

from .verdict import Status, ClaimStatus, Claim, ClaimVerdict, SentenceVerdict, STATUS_ICONS


@dataclass
class FormattedOutput:
    """포맷된 출력"""
    text: str
    status: Status
    has_uncertain: bool
    has_conflict: bool
    metadata: dict


class OutputFormatter:
    """
    상태별 출력 포맷터
    
    출력 형태:
    - OK: 그대로
    - UNCERTAIN: 불확실 부분 분리 + 톤 변환
    - CONFLICT: 충돌 명시 + 대안 제시
    
    핵심: CONFLICT라도 답변은 한다
    """
    
    # 템플릿
    TEMPLATES = {
        "ko": {
            Status.OK: "{content}",
            Status.UNCERTAIN: (
                "확인된 내용:\n{verified}\n\n"
                "불확실한 부분:\n{uncertain}"
            ),
            Status.CONFLICT: (
                "다음 정보에는 근거 충돌이 있습니다.\n\n"
                "{conflicts}\n\n"
                "현재로서는 어느 쪽이 확정적이라고 말하기 어렵습니다.\n"
                "추가 맥락(출처, 시점, 기준)이 있으면 더 정확히 판단할 수 있습니다."
            ),
        },
        "en": {
            Status.OK: "{content}",
            Status.UNCERTAIN: (
                "Confirmed:\n{verified}\n\n"
                "Uncertain:\n{uncertain}"
            ),
            Status.CONFLICT: (
                "The following information contains conflicting evidence.\n\n"
                "{conflicts}\n\n"
                "It is difficult to determine which is definitive at this time.\n"
                "Additional context (source, date, criteria) would help clarify."
            ),
        },
    }
    
    def __init__(self, lang: str = "ko"):
        self.lang = lang
        self.templates = self.TEMPLATES.get(lang, self.TEMPLATES["ko"])
    
    def format(self, verdict: SentenceVerdict) -> FormattedOutput:
        """
        SentenceVerdict를 포맷된 출력으로 변환
        """
        if verdict.status == Status.OK:
            return self._format_ok(verdict)
        elif verdict.status == Status.UNCERTAIN:
            return self._format_uncertain(verdict)
        else:
            return self._format_conflict(verdict)
    
    def _format_ok(self, verdict: SentenceVerdict) -> FormattedOutput:
        """OK 상태 포맷"""
        claims_text = []
        for cv in verdict.claims:
            icon = STATUS_ICONS.get(cv.claim.status, "")
            claims_text.append(f"{icon} {cv.claim.text}")
        
        content = "\n".join(claims_text) if claims_text else verdict.original
        
        return FormattedOutput(
            text=self.templates[Status.OK].format(content=content),
            status=Status.OK,
            has_uncertain=False,
            has_conflict=False,
            metadata={"claims": len(verdict.claims)},
        )
    
    def _format_uncertain(self, verdict: SentenceVerdict) -> FormattedOutput:
        """UNCERTAIN 상태 포맷"""
        verified = []
        uncertain = []
        
        for cv in verdict.claims:
            icon = STATUS_ICONS.get(cv.claim.status, "")
            line = f"{icon} {cv.claim.text}"
            
            if cv.claim.status == ClaimStatus.VERIFIED:
                verified.append(f"- {cv.claim.text}")
            else:
                # ESTIMATED, UNKNOWN
                uncertain.append(f"- {cv.claim.text}")
                if cv.claim.status == ClaimStatus.UNKNOWN:
                    uncertain[-1] += " (확인 필요)"
        
        verified_text = "\n".join(verified) if verified else "- (확인된 내용 없음)"
        uncertain_text = "\n".join(uncertain) if uncertain else "- (불확실한 부분 없음)"
        
        text = self.templates[Status.UNCERTAIN].format(
            verified=verified_text,
            uncertain=uncertain_text,
        )
        
        return FormattedOutput(
            text=text,
            status=Status.UNCERTAIN,
            has_uncertain=bool(uncertain),
            has_conflict=False,
            metadata={
                "verified_count": len(verified),
                "uncertain_count": len(uncertain),
            },
        )
    
    def _format_conflict(self, verdict: SentenceVerdict) -> FormattedOutput:
        """CONFLICT 상태 포맷"""
        conflicts = []
        
        for cv in verdict.claims:
            conflicts.append(f"- {cv.claim.text}")
            
            # 플래그가 있으면 추가
            if cv.flags:
                conflicts[-1] += f" [{', '.join(cv.flags[:2])}]"
        
        conflicts_text = "\n".join(conflicts) if conflicts else "- (상충 정보 없음)"
        
        text = self.templates[Status.CONFLICT].format(conflicts=conflicts_text)
        
        return FormattedOutput(
            text=text,
            status=Status.CONFLICT,
            has_uncertain=True,
            has_conflict=True,
            metadata={"conflict_count": len(conflicts)},
        )
    
    def format_simple(
        self,
        claims: List[Claim],
        status: Status,
    ) -> str:
        """간단한 포맷 (클레임 리스트 + 상태)"""
        if status == Status.OK:
            return "\n".join(
                f"{STATUS_ICONS.get(c.status, '')} {c.text}"
                for c in claims
            )
        
        elif status == Status.UNCERTAIN:
            verified = [c for c in claims if c.status == ClaimStatus.VERIFIED]
            others = [c for c in claims if c.status != ClaimStatus.VERIFIED]
            
            result = []
            if verified:
                result.append("확인된 사실:")
                result.extend(f"- {c.text}" for c in verified)
            if others:
                result.append("\n불확실한 부분:")
                for c in others:
                    suffix = " (확인 필요)" if c.status == ClaimStatus.UNKNOWN else ""
                    result.append(f"- {c.text}{suffix}")
            
            return "\n".join(result)
        
        else:  # CONFLICT
            result = ["다음 정보에는 근거 충돌이 있습니다:", ""]
            result.extend(f"- {c.text}" for c in claims)
            result.append("")
            result.append("추가 맥락이 있으면 더 정확히 판단할 수 있습니다.")
            return "\n".join(result)


if __name__ == "__main__":
    print("=== OutputFormatter 테스트 ===\n")
    
    formatter = OutputFormatter(lang="ko")
    
    # OK 테스트
    print("[ OK 예시 ]")
    claims_ok = [
        Claim(text="A는 B에 속한다", status=ClaimStatus.VERIFIED),
    ]
    print(formatter.format_simple(claims_ok, Status.OK))
    print()
    
    # UNCERTAIN 테스트
    print("[ UNCERTAIN 예시 ]")
    claims_uncertain = [
        Claim(text="A는 B에 속한다", status=ClaimStatus.VERIFIED),
        Claim(text="C는 D일 가능성이 있다", status=ClaimStatus.ESTIMATED),
        Claim(text="E의 수치는 확정 불가", status=ClaimStatus.UNKNOWN),
    ]
    print(formatter.format_simple(claims_uncertain, Status.UNCERTAIN))
    print()
    
    # CONFLICT 테스트
    print("[ CONFLICT 예시 ]")
    claims_conflict = [
        Claim(text="일부 자료에서는 A를 B로 분류", status=ClaimStatus.UNKNOWN),
        Claim(text="다른 관점에서는 C로 분류", status=ClaimStatus.UNKNOWN),
    ]
    print(formatter.format_simple(claims_conflict, Status.CONFLICT))
