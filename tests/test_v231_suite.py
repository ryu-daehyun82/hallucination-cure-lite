from pathlib import Path

import pytest

from core.gateless_v2.cure_gateless import HallucinationCureGateless
from core.gateless_v2.test_regression_v231 import ALL_CASES, evaluate_case, run_regression
from core.matcher import KBMatcher
from core.normalizer import EnglishNormalizer, KoreanNormalizer

ROOT = Path(__file__).resolve().parent.parent
_cure = HallucinationCureGateless()


@pytest.mark.parametrize("case", ALL_CASES, ids=[c["id"] for c in ALL_CASES])
def test_v231_locked_case(case):
    passed, reasons, result = evaluate_case(_cure, case)
    assert passed, f"{case['id']}: {reasons}; result={result}"


def test_v231_locked_regression_30_cases():
    summary = run_regression(verbose=False)
    assert summary["total"] == 30
    assert summary["failed"] == 0, f"Failures: {summary['failures']}"
    assert summary["passed"] == 30


def test_normalizers_and_kb_matcher_load():
    ko = KoreanNormalizer()
    en = EnglishNormalizer()
    assert ko.normalize("서울은 한국의 수도입니다.")
    assert en.normalize("The Earth revolves around the Sun.")

    matcher = KBMatcher(str(ROOT / "kb"))
    assert len(matcher.all_positives) > 0
